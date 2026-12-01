"""Live research-mode adapters and safety controls.

Live mode is **off by default** and is never exercised by the test-suite against a real
network. To run it you need all of: a config with ``"mode": "live"``, a providers file
with non-zero prices, the environment variable ``SOL_LIVE_AUTHORIZED=yes``, and the CLI
flag ``--authorize-live``. The runner prints a cost estimate first and refuses to start if
the estimate exceeds ``max_cost_usd``.

Adapters:

* ``openai_compatible``: any endpoint implementing the Chat Completions wire format
  (for example OpenAI, xAI, Google Gemini's compatibility endpoint, or a local
  open-weight model served by vLLM or Ollama). Set ``base_url`` accordingly.
* ``anthropic_messages``: the Anthropic Messages API.

Pricing is never hard-coded: prices change, so they must be supplied in the providers
file from the provider's current price list.
"""

from __future__ import annotations

import json
import os
import signal
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from types import FrameType
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from .base import ProviderError, ProviderReply, ProviderRequest
from .mock import estimate_tokens

Transport = Callable[[str, dict[str, str], bytes, float], tuple[int, bytes, dict[str, str]]]


def urllib_transport(
    url: str, headers: dict[str, str], body: bytes, timeout: float
) -> tuple[int, bytes, dict[str, str]]:
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read(), dict(resp.headers)
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), dict(exc.headers or {})
    except (urllib.error.URLError, TimeoutError) as exc:
        raise ProviderError(f"transport error: {exc}", retryable=True) from exc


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


class BudgetExceeded(RuntimeError):
    pass


class EmergencyStop(RuntimeError):
    pass


@dataclass
class LiveGuard:
    """Enforces cost and request ceilings, pacing and emergency stop for live runs."""

    limits: LiveLimits
    stop_file: Path
    spent_usd: float = 0.0
    requests: int = 0
    _last: float = 0.0
    _stopped: bool = field(default=False, repr=False)

    def install_signal_handler(self) -> None:
        def handler(_sig: int, _frm: FrameType | None) -> None:
            self._stopped = True

        signal.signal(signal.SIGINT, handler)

    def before_request(self, estimated_cost: float) -> None:
        if self._stopped or self.stop_file.exists() or os.environ.get("SOL_EMERGENCY_STOP") == "1":
            raise EmergencyStop("emergency stop requested; progress is checkpointed")
        if self.requests + 1 > self.limits.max_requests:
            raise BudgetExceeded(f"request ceiling {self.limits.max_requests} reached")
        if self.spent_usd + estimated_cost > self.limits.max_cost_usd:
            raise BudgetExceeded(f"cost ceiling ${self.limits.max_cost_usd:.2f} would be exceeded")
        wait = self.limits.min_interval_s - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()

    def after_request(self, cost: float) -> None:
        self.requests += 1
        self.spent_usd += cost


def _cost(cfg: LiveModelConfig, in_tok: int, out_tok: int) -> float:
    return (in_tok * cfg.usd_per_mtok_input + out_tok * cfg.usd_per_mtok_output) / 1e6


def estimate_request_cost(cfg: LiveModelConfig, request: ProviderRequest) -> float:
    """Upper-bound estimate: prompt tokens plus the full output-token allowance."""
    return _cost(cfg, estimate_tokens(request.system_prompt + request.user_prompt), request.max_output_tokens)


class LiveProvider:
    """HTTP adapter for one live model. Requires a :class:`LiveGuard`."""

    simulated = False

    def __init__(self, cfg: LiveModelConfig, guard: LiveGuard, transport: Transport = urllib_transport):
        if cfg.adapter not in ("openai_compatible", "anthropic_messages"):
            raise ValueError(f"unknown adapter {cfg.adapter}")
        if cfg.usd_per_mtok_input <= 0 or cfg.usd_per_mtok_output <= 0:
            raise ValueError(f"{cfg.model_id}: live pricing must be set so the budget can be enforced")
        self.cfg = cfg
        self.guard = guard
        self.transport = transport
        self.name = cfg.adapter

    def _payload(self, r: ProviderRequest) -> tuple[str, dict[str, str], dict[str, Any]]:
        key = os.environ.get(self.cfg.api_key_env, "")
        if not key and not self.cfg.base_url.startswith(("http://localhost", "http://127.0.0.1")):
            raise ProviderError(f"environment variable {self.cfg.api_key_env} is not set", retryable=False)
        if self.cfg.adapter == "openai_compatible":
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
            headers = {"Content-Type": "application/json", "x-api-key": key, "anthropic-version": "2023-06-01"}
        return url, headers, body

    def complete(self, request: ProviderRequest) -> ProviderReply:
        self.guard.before_request(estimate_request_cost(self.cfg, request))
        url, headers, body = self._payload(request)
        t0 = time.monotonic()
        status, raw, resp_headers = self.transport(
            url, headers, json.dumps(body).encode(), self.guard.limits.request_timeout_s
        )
        latency = (time.monotonic() - t0) * 1000
        if status == 429 or status >= 500:
            retry_after = resp_headers.get("retry-after") or resp_headers.get("Retry-After")
            self.guard.after_request(0.0)
            raise ProviderError(
                f"HTTP {status}", retryable=True, retry_after_s=float(retry_after) if retry_after else None
            )
        if status >= 400:
            self.guard.after_request(0.0)
            raise ProviderError(f"HTTP {status}: {raw[:200]!r}", retryable=False)
        data = json.loads(raw)
        if self.cfg.adapter == "openai_compatible":
            text = data["choices"][0]["message"]["content"] or ""
            usage = data.get("usage", {})
            in_tok, out_tok = int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0))
        else:
            text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
            usage = data.get("usage", {})
            in_tok, out_tok = int(usage.get("input_tokens", 0)), int(usage.get("output_tokens", 0))
        cost = _cost(self.cfg, in_tok, out_tok)
        self.guard.after_request(cost)
        return ProviderReply(
            raw_text=text,
            input_tokens=in_tok,
            output_tokens=out_tok,
            latency_ms=round(latency, 1),
            cost_usd=cost,
            simulated=False,
            provider=self.cfg.adapter,
            model_id=self.cfg.model_id,
        )


def load_live_models(path: Path) -> dict[str, LiveModelConfig]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {k: LiveModelConfig.model_validate(v) for k, v in raw["models"].items()}


def assert_live_authorized(cli_flag: bool) -> None:
    if not cli_flag or os.environ.get("SOL_LIVE_AUTHORIZED") != "yes":
        raise PermissionError(
            "live mode requires --authorize-live and SOL_LIVE_AUTHORIZED=yes; "
            "run `oversight-lab estimate` first to see the projected cost"
        )
