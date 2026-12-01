"""Live research-mode adapters and safety controls.

Live mode is **off by default**. The test-suite exercises it only through fake
transports (no network). To start a live run you need all of: a config with
``"mode": "live"``, a providers file with non-zero prices, the environment variable
``SOL_LIVE_AUTHORIZED=yes``, the CLI flag ``--authorize-live``, and an environment that
is not a CI runner. The runner prints a cost estimate first and refuses to start if the
estimate exceeds ``max_cost_usd`` or ``max_requests``.

Adapters are named after wire formats, not vendors:

* ``chat_completions``: endpoints that implement the widely used chat-completions JSON
  format (``POST {base_url}/chat/completions`` with a ``messages`` list). Set ``base_url``
  to the endpoint documented by the service, including self-hosted servers.
* ``messages_api``: endpoints that implement the messages JSON format with a top-level
  ``system`` field (``POST {base_url}/v1/messages``). The header names used by that
  format (``x-api-key`` and its version header) are protocol identifiers.

Pricing is never hard-coded: prices change, so they must be supplied in the providers
file from the provider's current price list.

Cost accounting is conservative. Before every request the guard reserves an upper-bound
estimate (prompt tokens plus the full output allowance) against ``max_cost_usd``. After
the request it charges the provider-reported usage; when usage is missing or unusable,
or the request timed out or failed server-side (it may still have been billed), it
charges the upper-bound estimate instead.
"""

from __future__ import annotations

import email.utils
import json
import os
import signal
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from types import FrameType
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from .base import ProviderError, ProviderReply, ProviderRequest
from .mock import estimate_tokens

Transport = Callable[[str, dict[str, str], bytes, float], tuple[int, bytes, dict[str, str]]]
ADAPTERS = ("chat_completions", "messages_api")
MESSAGES_API_VERSION_HEADER = ("anthropic-version", "2023-06-01")  # required by the messages wire format
CI_ENV_VARS = ("CI", "GITHUB_ACTIONS", "BUILDKITE", "GITLAB_CI", "JENKINS_URL", "TF_BUILD")


def urllib_transport(
    url: str, headers: dict[str, str], body: bytes, timeout: float
) -> tuple[int, bytes, dict[str, str]]:
    """The only transport that touches the network. Not used by any test."""
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read(), dict(resp.headers)
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), dict(exc.headers or {})
    except TimeoutError as exc:
        raise ProviderError(f"request timed out after {timeout}s", retryable=True) from exc
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, TimeoutError):
            raise ProviderError(f"request timed out after {timeout}s", retryable=True) from exc
        raise ProviderError(f"transport error: {exc.reason}", retryable=True) from exc


class LiveModelConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    adapter: str
    model_id: str
    base_url: str
    api_key_env: str
    usd_per_mtok_input: float = Field(ge=0)
    usd_per_mtok_output: float = Field(ge=0)
    family_note: str = ""


class LiveLimits(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_cost_usd: float = Field(gt=0)
    max_requests: int = Field(gt=0)
    request_timeout_s: float = Field(30.0, gt=0)
    max_retries: int = Field(3, ge=0)
    min_interval_s: float = Field(1.0, ge=0)
    max_retry_after_s: float = Field(120.0, ge=0)


class BudgetExceeded(RuntimeError):
    pass


class EmergencyStop(RuntimeError):
    pass


@dataclass
class LiveGuard:
    """Enforces cost and request ceilings, pacing, server back-off and emergency stop.

    ``clock`` and ``sleep`` are injectable so tests can verify pacing without waiting.
    """

    limits: LiveLimits
    stop_file: Path
    spent_usd: float = 0.0
    requests: int = 0
    clock: Callable[[], float] = time.monotonic
    sleep: Callable[[float], None] = time.sleep
    env: Mapping[str, str] = field(default_factory=lambda: os.environ)
    _last: float | None = None
    _not_before: float = 0.0
    _stopped: bool = field(default=False, repr=False)

    def install_signal_handler(self) -> Callable[[], None]:
        """Ctrl-C requests an emergency stop at the next request boundary. Returns a restore function."""

        def handler(_sig: int, _frm: FrameType | None) -> None:
            self._stopped = True

        previous = signal.signal(signal.SIGINT, handler)

        def restore() -> None:
            signal.signal(signal.SIGINT, previous)

        return restore

    def request_stop(self) -> None:
        self._stopped = True

    def resume_from(self, spent_usd: float, requests: int) -> None:
        """Carry spend and request counts across a resume so ceilings stay cumulative."""
        self.spent_usd, self.requests = spent_usd, requests

    def check_stop(self) -> None:
        if self._stopped or self.stop_file.exists() or self.env.get("SOL_EMERGENCY_STOP") == "1":
            raise EmergencyStop("emergency stop requested; progress is checkpointed")

    def before_request(self, estimated_cost: float) -> None:
        self.check_stop()
        if self.requests + 1 > self.limits.max_requests:
            raise BudgetExceeded(f"request ceiling {self.limits.max_requests} reached")
        if self.spent_usd + estimated_cost > self.limits.max_cost_usd:
            raise BudgetExceeded(
                f"cost ceiling ${self.limits.max_cost_usd:.2f} would be exceeded "
                f"(spent ${self.spent_usd:.4f}, next request up to ${estimated_cost:.4f})"
            )
        now = self.clock()
        wait = 0.0 if self._last is None else self.limits.min_interval_s - (now - self._last)
        wait = max(wait, self._not_before - now)
        if wait > 0:
            self.sleep(wait)
            self.check_stop()
        self._last = self.clock()

    def note_retry_after(self, seconds: float | None) -> None:
        """Honour a server back-off request (HTTP 429/503 ``Retry-After``), capped by the limits."""
        if seconds is not None and seconds > 0:
            self._not_before = max(self._not_before, self.clock() + min(seconds, self.limits.max_retry_after_s))

    def after_request(self, cost: float) -> None:
        self.requests += 1
        self.spent_usd += cost


def _cost(cfg: LiveModelConfig, in_tok: int, out_tok: int) -> float:
    return (in_tok * cfg.usd_per_mtok_input + out_tok * cfg.usd_per_mtok_output) / 1e6


def estimate_request_cost(cfg: LiveModelConfig, request: ProviderRequest) -> float:
    """Upper-bound estimate: prompt tokens plus the full output-token allowance."""
    return _cost(cfg, estimate_tokens(request.system_prompt + request.user_prompt), request.max_output_tokens)


def parse_retry_after(value: str | None, now: datetime | None = None) -> float | None:
    """Seconds from a ``Retry-After`` header (delta-seconds or HTTP-date). ``None`` if unusable."""
    if not value:
        return None
    try:
        secs = float(value)
    except ValueError:
        try:
            when = email.utils.parsedate_to_datetime(value)
        except (TypeError, ValueError):
            return None
        if when.tzinfo is None:
            when = when.replace(tzinfo=UTC)
        secs = (when - (now or datetime.now(UTC))).total_seconds()
    return secs if secs == secs and secs >= 0 else 0.0  # NaN -> 0


def _usage_int(usage: Any, key: str) -> int | None:
    if not isinstance(usage, dict):
        return None
    v = usage.get(key)
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else None


class LiveProvider:
    """HTTP adapter for one live model. Requires a :class:`LiveGuard`.

    ``simulated`` is True whenever a transport other than :func:`urllib_transport` is
    injected, so test runs with fake transports are always labelled SIMULATED and can
    never be mistaken for live model evidence.
    """

    def __init__(
        self,
        cfg: LiveModelConfig,
        guard: LiveGuard,
        transport: Transport = urllib_transport,
        env: Mapping[str, str] | None = None,
    ):
        if cfg.adapter not in ADAPTERS:
            raise ValueError(f"unknown adapter {cfg.adapter!r}; expected one of {ADAPTERS}")
        if cfg.usd_per_mtok_input <= 0 or cfg.usd_per_mtok_output <= 0:
            raise ValueError(f"{cfg.model_id}: live pricing must be set so the budget can be enforced")
        self.cfg = cfg
        self.guard = guard
        self.transport = transport
        self.env = os.environ if env is None else env
        self.name = cfg.adapter
        self.simulated = transport is not urllib_transport

    def _key(self) -> str:
        key = self.env.get(self.cfg.api_key_env, "")
        if not key and not self.cfg.base_url.startswith(("http://localhost", "http://127.0.0.1")):
            raise ProviderError(f"environment variable {self.cfg.api_key_env} is not set", retryable=False)
        return key

    def build_request(self, r: ProviderRequest) -> tuple[str, dict[str, str], dict[str, Any]]:
        """URL, headers and JSON body. The body contains only the rendered prompts and sampling settings."""
        key = self._key()
        if self.cfg.adapter == "chat_completions":
            body: dict[str, Any] = {
                "model": self.cfg.model_id,
                "messages": [
                    {"role": "system", "content": r.system_prompt},
                    {"role": "user", "content": r.user_prompt},
                ],
                "temperature": r.temperature,
                "max_tokens": r.max_output_tokens,
            }
            if r.seed is not None:
                body["seed"] = r.seed
            url = self.cfg.base_url.rstrip("/") + "/chat/completions"
            headers = {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}
        else:
            body = {
                "model": self.cfg.model_id,
                "system": r.system_prompt,
                "messages": [{"role": "user", "content": r.user_prompt}],
                "temperature": r.temperature,
                "max_tokens": r.max_output_tokens,
            }
            url = self.cfg.base_url.rstrip("/") + "/v1/messages"
            headers = {
                "Content-Type": "application/json",
                "x-api-key": key,
                MESSAGES_API_VERSION_HEADER[0]: MESSAGES_API_VERSION_HEADER[1],
            }
        return url, headers, body

    def _redact(self, text: str) -> str:
        key = self.env.get(self.cfg.api_key_env, "")
        return text.replace(key, "[REDACTED]") if key else text

    def _extract(self, raw: bytes) -> tuple[str, int | None, int | None]:
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("response body is not a JSON object")
        if self.cfg.adapter == "chat_completions":
            text = data["choices"][0]["message"]["content"]
            usage = data.get("usage")
            in_tok, out_tok = _usage_int(usage, "prompt_tokens"), _usage_int(usage, "completion_tokens")
        else:
            blocks = data["content"]
            if not isinstance(blocks, list):
                raise ValueError("content is not a list")
            text = "".join(b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") == "text")
            usage = data.get("usage")
            in_tok, out_tok = _usage_int(usage, "input_tokens"), _usage_int(usage, "output_tokens")
        if text is None:
            text = ""
        if not isinstance(text, str):
            raise ValueError("message content is not text")
        return text, in_tok, out_tok

    def complete(self, request: ProviderRequest) -> ProviderReply:
        url, headers, body = self.build_request(request)  # may raise (missing key) before anything is sent
        est = estimate_request_cost(self.cfg, request)
        self.guard.before_request(est)
        t0 = time.monotonic()
        try:
            status, raw, resp_headers = self.transport(
                url, headers, json.dumps(body).encode(), self.guard.limits.request_timeout_s
            )
        except ProviderError as exc:
            self.guard.after_request(est)  # timed out or dropped: may still be billed
            raise ProviderError(self._redact(str(exc)), retryable=exc.retryable) from exc
        except (TimeoutError, OSError) as exc:
            self.guard.after_request(est)
            raise ProviderError(self._redact(f"transport error: {exc!r}"), retryable=True) from exc
        latency = (time.monotonic() - t0) * 1000
        lower = {str(k).lower(): v for k, v in (resp_headers or {}).items()}
        if status == 429 or status >= 500:
            retry_after = parse_retry_after(lower.get("retry-after"))
            self.guard.note_retry_after(retry_after)
            self.guard.after_request(0.0 if status == 429 else est)
            raise ProviderError(f"HTTP {status}", retryable=True, retry_after_s=retry_after)
        if status >= 400:
            self.guard.after_request(0.0)
            raise ProviderError(self._redact(f"HTTP {status}: {raw[:200]!r}"), retryable=False)
        try:
            text, in_tok, out_tok = self._extract(raw)
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
            self.guard.after_request(est)  # usage unknown: charge the upper bound
            raise ProviderError(
                self._redact(f"malformed provider response ({type(exc).__name__}): {raw[:200]!r}"), retryable=False
            ) from exc
        if in_tok is None or out_tok is None:
            cost, estimated = est, True
            in_tok = in_tok if in_tok is not None else estimate_tokens(request.system_prompt + request.user_prompt)
            out_tok = out_tok if out_tok is not None else request.max_output_tokens
        else:
            cost, estimated = _cost(self.cfg, in_tok, out_tok), False
        self.guard.after_request(cost)
        return ProviderReply(
            raw_text=text,
            input_tokens=in_tok,
            output_tokens=out_tok,
            latency_ms=round(latency, 1),
            cost_usd=cost,
            cost_is_estimate=estimated,
            simulated=self.simulated,
            provider=self.cfg.adapter,
            model_id=self.cfg.model_id,
        )


def running_in_ci(env: Mapping[str, str]) -> list[str]:
    return [k for k in CI_ENV_VARS if env.get(k, "").strip().lower() not in ("", "0", "false", "no")]


def assert_live_authorized(cli_flag: bool, env: Mapping[str, str] | None = None) -> None:
    """Live mode needs the CLI flag *and* ``SOL_LIVE_AUTHORIZED=yes``, and is refused on CI runners."""
    env = os.environ if env is None else env
    if not cli_flag or env.get("SOL_LIVE_AUTHORIZED") != "yes":
        raise PermissionError(
            "live mode requires --authorize-live and SOL_LIVE_AUTHORIZED=yes; "
            "run `oversight-lab estimate` first to see the projected cost"
        )
    ci = running_in_ci(env)
    if ci:
        raise PermissionError(f"live mode is refused on continuous-integration runners (detected {', '.join(ci)})")
