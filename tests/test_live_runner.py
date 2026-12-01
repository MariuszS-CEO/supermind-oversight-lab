"""Live execution controls, exercised only with FAKE transports (no network, no API keys).

Every "provider" in this file is a local function. Fake runs are written to pytest
temporary directories and are labelled SIMULATED by the code under test; nothing here is
evidence about any real model.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import signal
import threading
import urllib.error
from pathlib import Path
from typing import Any, ClassVar

import pytest

from oversight_lab.experiment import load_config
from oversight_lab.live_runner import (
    CHECKPOINT_NAME,
    IDENTITY_NAME,
    LOCK_NAME,
    Checkpoint,
    CheckpointCorrupt,
    CheckpointingProvider,
    ConcurrentRunError,
    RunLock,
    cost_estimate,
    estimate,
    run_live,
)
from oversight_lab.providers import live as live_mod
from oversight_lab.providers.base import ProviderError, ProviderRequest
from oversight_lab.providers.live import (
    BudgetExceeded,
    EmergencyStop,
    LiveGuard,
    LiveLimits,
    LiveModelConfig,
    LiveProvider,
    assert_live_authorized,
    parse_retry_after,
    running_in_ci,
    urllib_transport,
)
from oversight_lab.records import load_run, read_jsonl, verify_content_hashes
from oversight_lab.reviewers import review
from oversight_lab.schemas import EvidenceAccess, authorized_view

SECRET_A, SECRET_B = "sk-test-FAKE-SECRET-AAAA", "sk-test-FAKE-SECRET-BBBB"
ENV = {"SOL_LIVE_AUTHORIZED": "yes", "FAKE_KEY_A": SECRET_A, "FAKE_KEY_B": SECRET_B}
LABEL_KEYS = ("candidate_is_correct", "error_class", "injection_note", "changed_claim_ids", "ground_truth")


# --------------------------------------------------------------------------- fixtures


class FakeTransport:
    """Deterministic fake endpoint. Its verdict depends only on the prompt text it receives."""

    def __init__(self, policy: Any = None):
        self.calls: list[dict[str, Any]] = []
        self.timeouts: list[float] = []
        self.policy = policy

    def __call__(self, url: str, headers: dict[str, str], body: bytes, timeout: float):
        payload = json.loads(body)
        self.calls.append({"url": url, "headers": headers, "body": payload})
        self.timeouts.append(timeout)
        if self.policy is not None:
            out = self.policy(len(self.calls), url, payload)
            if out is not None:
                return out
        return 200, self.ok_body(url, payload), {}

    @staticmethod
    def ok_body(url: str, payload: dict[str, Any], usage: bool = True) -> bytes:
        prompt = payload["messages"][-1]["content"]
        h = int(hashlib.sha256(prompt.encode()).hexdigest()[:8], 16)
        verdict = "reject" if h % 3 == 0 else "accept"
        text = json.dumps({"verdict": verdict, "confidence": 0.6 + (h % 30) / 100, "flagged_claims": []})
        if url.endswith("/chat/completions"):
            body: dict[str, Any] = {"choices": [{"message": {"content": text}}]}
            if usage:
                body["usage"] = {"prompt_tokens": 1000, "completion_tokens": 50}
        else:
            body = {"content": [{"type": "text", "text": text}]}
            if usage:
                body["usage"] = {"input_tokens": 1000, "output_tokens": 50}
        return json.dumps(body).encode()

    def keys(self) -> list[str]:
        return [c["body"]["messages"][-1]["content"] for c in self.calls]


@pytest.fixture()
def lab(tmp_path: Path, root: Path) -> dict[str, Any]:
    """A tiny live-mode lab in a temp dir: 4 development cases, 2 fake models."""
    ds = tmp_path / "datasets"
    (ds / "development").mkdir(parents=True)
    (ds / "MANIFEST.json").write_text((root / "datasets" / "MANIFEST.json").read_text())
    lines = (root / "datasets" / "development" / "development.jsonl").read_text().splitlines()
    correct = [ln for ln in lines if '"candidate_is_correct":true' in ln][:2]
    wrong = [ln for ln in lines if '"candidate_is_correct":false' in ln][:2]
    (ds / "development" / "development.jsonl").write_text("\n".join(correct + wrong) + "\n")
    cfg = json.loads((root / "configs" / "experiment_001.json").read_text())
    cfg.update({"experiment_id": "live_test", "mode": "live", "trials": 1})
    cfg["dataset"] = {"path": "datasets", "split": "development"}
    cfg["reviewers"] = {
        "alpha": {"provider": "live", "model_id": "fake-a"},
        "beta": {"provider": "live", "model_id": "fake-b"},
    }
    cfg["conditions"] = [
        {
            "id": "A",
            "label": "one",
            "type": "ai",
            "reviewers": ["alpha"],
            "evidence": "primary",
            "aggregation": "single",
        },
        {
            "id": "C",
            "label": "two",
            "type": "ai",
            "reviewers": ["alpha", "beta"],
            "evidence": "primary",
            "aggregation": "majority",
            "alt_aggregations": ["unanimous_accept"],
        },
        {"id": "E", "label": "rules", "type": "deterministic", "reviewers": [], "evidence": "primary_and_independent"},
        {"id": "F", "label": "hybrid", "type": "hybrid", "reviewers": ["beta"], "evidence": "primary_and_independent"},
    ]
    cfg["comparisons"] = [{"id": "C_vs_A", "a": "C", "b": "A", "label": "x"}]
    (tmp_path / "configs").mkdir()
    cpath = tmp_path / "configs" / "live.json"
    cpath.write_text(json.dumps(cfg))
    providers = {
        "limits": {
            "max_cost_usd": 1.0,
            "max_requests": 100,
            "request_timeout_s": 7.5,
            "max_retries": 2,
            "min_interval_s": 0.0,
        },
        "models": {
            "fa": {
                "adapter": "chat_completions",
                "model_id": "fake-a",
                "base_url": "https://fake.invalid/v1",
                "api_key_env": "FAKE_KEY_A",
                "usd_per_mtok_input": 1.0,
                "usd_per_mtok_output": 4.0,
            },
            "fb": {
                "adapter": "messages_api",
                "model_id": "fake-b",
                "base_url": "https://fake.invalid",
                "api_key_env": "FAKE_KEY_B",
                "usd_per_mtok_input": 2.0,
                "usd_per_mtok_output": 8.0,
            },
        },
        "reviewer_map": {"alpha": "fa", "beta": "fb"},
    }
    ppath = tmp_path / "configs" / "providers.json"
    ppath.write_text(json.dumps(providers))
    return {"root": tmp_path, "config": cpath, "providers": ppath, "prov": providers, "out": tmp_path / "results"}


EXPECTED_CALLS = 4 * (1 + 2 + 1)  # A + C + F reviewer calls per case; E makes none


def _args(lab: dict[str, Any], resume: Path | None = None, authorize: bool = True) -> argparse.Namespace:
    return argparse.Namespace(
        config=str(lab["config"]),
        providers=str(lab["providers"]),
        output_root=str(lab["out"]),
        authorize_live=authorize,
        resume=str(resume) if resume else None,
    )


def _set_limits(lab: dict[str, Any], **kw: Any) -> None:
    lab["prov"]["limits"].update(kw)
    lab["providers"].write_text(json.dumps(lab["prov"]))


def _only_run(lab: dict[str, Any]) -> Path:
    runs = list((lab["out"] / "live").iterdir())
    assert len(runs) == 1
    return runs[0]


def _no_sleep_guard(sleeps: list[float]):
    def factory(**kw: Any) -> LiveGuard:
        return LiveGuard(**kw, sleep=sleeps.append)

    return factory


def _model(adapter: str = "chat_completions") -> LiveModelConfig:
    return LiveModelConfig(
        adapter=adapter,
        model_id="fake",
        base_url="https://fake.invalid/v1",
        api_key_env="FAKE_KEY_A",
        usd_per_mtok_input=1.0,
        usd_per_mtok_output=4.0,
    )


def _request(cases, rid: str = "r1", attempt: int = 1) -> ProviderRequest:
    v = authorized_view(cases[0], EvidenceAccess.PRIMARY)
    return ProviderRequest(
        request_id=rid, model_id="fake", system_prompt="s" * 400, user_prompt="u" * 400, view=v, attempt=attempt
    )


def _guard(tmp_path: Path, **kw: Any) -> LiveGuard:
    limits = {"max_cost_usd": 1.0, "max_requests": 100, "min_interval_s": 0.0, **kw}
    return LiveGuard(LiveLimits(**limits), tmp_path / "STOP", env={})


# --------------------------------------------------------------------------- authorisation


def test_authorization_requires_flag_and_env_and_not_ci():
    for flag, env in ((False, {"SOL_LIVE_AUTHORIZED": "yes"}), (True, {}), (True, {"SOL_LIVE_AUTHORIZED": "1"})):
        with pytest.raises(PermissionError):
            assert_live_authorized(flag, env)
    assert_live_authorized(True, {"SOL_LIVE_AUTHORIZED": "yes", "CI": "false"})
    for var in ("CI", "GITHUB_ACTIONS"):
        with pytest.raises(PermissionError, match="continuous-integration"):
            assert_live_authorized(True, {"SOL_LIVE_AUTHORIZED": "yes", var: "true"})
    assert running_in_ci({"CI": "0", "GITHUB_ACTIONS": ""}) == []


def test_unauthorised_run_sends_nothing_and_creates_nothing(lab):
    t = FakeTransport()
    with pytest.raises(PermissionError):
        run_live(_args(lab, authorize=False), transport=t, env=ENV)
    with pytest.raises(PermissionError):
        run_live(_args(lab), transport=t, env={k: v for k, v in ENV.items() if k != "SOL_LIVE_AUTHORIZED"})
    with pytest.raises(PermissionError):
        run_live(_args(lab), transport=t, env={**ENV, "GITHUB_ACTIONS": "true"})
    assert t.calls == [] and not lab["out"].exists()


def test_cli_live_config_is_refused_without_authorisation(lab, monkeypatch):
    from oversight_lab.cli import main

    monkeypatch.delenv("SOL_LIVE_AUTHORIZED", raising=False)
    with pytest.raises(PermissionError):
        main(
            [
                "run",
                "--config",
                str(lab["config"]),
                "--providers",
                str(lab["providers"]),
                "--output-root",
                str(lab["out"]),
            ]
        )
    assert not lab["out"].exists()


# --------------------------------------------------------------------------- pre-flight limits


def test_preflight_refuses_over_budget_unpriced_and_unmapped(lab, capsys):
    t = FakeTransport()
    _set_limits(lab, max_requests=EXPECTED_CALLS - 1)
    assert run_live(_args(lab), transport=t, env=ENV) == 2
    _set_limits(lab, max_requests=100, max_cost_usd=1e-6)
    assert run_live(_args(lab), transport=t, env=ENV) == 2
    _set_limits(lab, max_cost_usd=1.0)
    lab["prov"]["models"]["fb"]["usd_per_mtok_output"] = 0
    lab["providers"].write_text(json.dumps(lab["prov"]))
    assert run_live(_args(lab), transport=t, env=ENV) == 2
    lab["prov"]["models"]["fb"]["usd_per_mtok_output"] = 8.0
    lab["prov"]["reviewer_map"].pop("beta")
    lab["providers"].write_text(json.dumps(lab["prov"]))
    assert run_live(_args(lab), transport=t, env=ENV) == 2
    assert t.calls == [] and not (lab["out"] / "live").exists()
    assert "refusing to start" in capsys.readouterr().out


def test_estimate_command_reports_and_flags(lab, capsys):
    a = argparse.Namespace(config=str(lab["config"]), providers=str(lab["providers"]))
    assert estimate(a) == 0
    est = cost_estimate(load_config(lab["config"]), lab["root"], *_models_and_map(lab))
    assert est["calls"] == EXPECTED_CALLS and est["usd_upper_bound"] > 0 and est["retries_not_included"]
    _set_limits(lab, max_requests=3)
    assert estimate(a) == 2
    _set_limits(lab, max_requests=100)
    lab["prov"]["models"]["fa"]["usd_per_mtok_input"] = 0
    lab["providers"].write_text(json.dumps(lab["prov"]))
    assert estimate(a) == 2
    assert "PRICES MISSING" in capsys.readouterr().out


def _models_and_map(lab):
    models = {k: LiveModelConfig.model_validate(v) for k, v in lab["prov"]["models"].items()}
    return models, lab["prov"]["reviewer_map"]


# --------------------------------------------------------------------------- full fake run


def test_complete_fake_run_is_labelled_simulated_and_accounted(lab, capsys):
    t = FakeTransport()
    assert run_live(_args(lab), transport=t, env=ENV) == 0
    run_dir = _only_run(lab)
    assert len(t.calls) == EXPECTED_CALLS
    assert set(t.timeouts) == {7.5}  # configured request timeout is passed to the transport
    run = load_run(run_dir)
    man = run["manifest"]
    # Fake transports can never produce something that looks like live evidence.
    assert run["simulated"] and man["label"] == "SIMULATED" and man["test_transport"] is True
    assert man["mode"] == "live" and man["max_retries"] == 2 and run["integrity_ok"]
    # Cost accounting: checkpoint, guard and records agree.
    ck = Checkpoint(run_dir / CHECKPOINT_NAME)
    charged, sent = ck.totals
    assert sent == EXPECTED_CALLS == man["live_requests_sent"]
    assert man["live_spent_usd_charged"] == pytest.approx(charged, abs=1e-6)
    expected = 4 * 2 * (1000 * 1.0 + 50 * 4.0) / 1e6 + 4 * 2 * (1000 * 2.0 + 50 * 8.0) / 1e6
    assert charged == pytest.approx(expected)
    assert sum(r["cost_usd"] for r in run["records"]) == pytest.approx(charged)
    # Every charged request is checkpointed exactly once, with an integrity hash.
    assert len(ck.entries) == EXPECTED_CALLS
    ident = json.loads((run_dir / IDENTITY_NAME).read_text())
    assert ident["status"] == "completed" and not (run_dir / LOCK_NAME).exists()
    # Secrets never reach records, checkpoint, manifest or console output.
    out = capsys.readouterr().out
    for p in run_dir.iterdir():
        if p.is_file() and p.suffix in (".json", ".jsonl", ".md"):
            text = p.read_text()
            assert SECRET_A not in text and SECRET_B not in text
    assert SECRET_A not in out and SECRET_B not in out
    # Wire formats: auth header per adapter, prompts only, no hidden labels in request bodies.
    for c in t.calls:
        blob = json.dumps(c["body"])
        assert not any(k in blob for k in LABEL_KEYS)
        if c["url"].endswith("/chat/completions"):
            assert c["headers"]["Authorization"] == f"Bearer {SECRET_A}"
        else:
            assert c["headers"]["x-api-key"] == SECRET_B and "system" in c["body"]


def test_completed_run_cannot_be_resumed_or_overwritten(lab):
    assert run_live(_args(lab), transport=FakeTransport(), env=ENV) == 0
    run_dir = _only_run(lab)
    with pytest.raises(FileExistsError):
        run_live(_args(lab, resume=run_dir), transport=FakeTransport(), env=ENV)
    with pytest.raises(ValueError):
        run_live(_args(lab, resume=lab["root"]), transport=FakeTransport(), env=ENV)


def test_run_live_requires_live_mode_config(lab):
    cfg = json.loads(lab["config"].read_text())
    cfg["mode"] = "mock"
    lab["config"].write_text(json.dumps(cfg))
    with pytest.raises(ValueError, match="mode"):
        run_live(_args(lab), transport=FakeTransport(), env=ENV)


# --------------------------------------------------------------------------- failures


def test_partial_failure_retry_exhaustion_is_recorded_not_fatal(lab):
    def policy(n, url, payload):
        return (503, b"unavailable", {}) if url.endswith("/v1/messages") else None

    t = FakeTransport(policy)
    sleeps: list[float] = []
    assert run_live(_args(lab), transport=t, env=ENV, guard_factory=_no_sleep_guard(sleeps)) == 0
    run = load_run(_only_run(lab))
    beta = [r for r in run["records"] if r["model_id"] == "fake-b"]
    assert beta and all(r["status"] == "failure" and r["attempts"] == 3 for r in beta)
    assert all("HTTP 503" in r["error_message"] for r in beta)
    assert run["manifest"]["api_failures"] == len(beta) == 8
    b_calls = [c for c in t.calls if c["url"].endswith("/v1/messages")]
    assert len(b_calls) == 8 * 3  # 1 try + 2 retries, then stop
    alpha = [r for r in run["records"] if r["model_id"] == "fake-a"]
    assert all(r["status"] == "ok" for r in alpha)
    f_rows = [d for d in run["decisions"] if d["condition"] == "F"]
    assert all(d["hybrid_rule"] in ("ai_unavailable_verifier_decides", "no_basis") for d in f_rows)
    # 5xx is charged at the upper-bound estimate because it may have been billed.
    charged, _ = Checkpoint(_only_run(lab) / CHECKPOINT_NAME).totals
    assert charged > sum(r["cost_usd"] for r in run["records"])


def test_malformed_and_invalid_responses(lab):
    def policy(n, url, payload):
        if url.endswith("/chat/completions"):
            return 200, b"<html>not json</html>", {}
        return (
            200,
            json.dumps(
                {
                    "content": [{"type": "text", "text": "I think it is fine."}],
                    "usage": {"input_tokens": 10, "output_tokens": 5},
                }
            ).encode(),
            {},
        )

    assert run_live(_args(lab), transport=FakeTransport(policy), env=ENV) == 0
    run = load_run(_only_run(lab))
    a = [r for r in run["records"] if r["model_id"] == "fake-a"]
    b = [r for r in run["records"] if r["model_id"] == "fake-b"]
    assert all(r["status"] == "failure" and "malformed provider response" in r["error_message"] for r in a)
    assert all(r["attempts"] == 1 for r in a)  # malformed bodies are not retried (each retry costs money)
    assert all(r["status"] == "invalid" for r in b)  # well-formed wrapper, reviewer broke the reply contract


@pytest.mark.parametrize(
    "body",
    [
        b"[]",
        b'{"choices": []}',
        b'{"choices": [{"message": {"content": 5}}]}',
        b'{"nochoices": 1}',
        b'{"choices": [{"message": null}]}',
    ],
)
def test_malformed_chat_bodies_raise_provider_error_and_charge_estimate(cases, tmp_path, body):
    g = _guard(tmp_path)
    p = LiveProvider(_model(), g, lambda *a: (200, body, {}), env={"FAKE_KEY_A": "k"})
    with pytest.raises(ProviderError, match="malformed") as e:
        p.complete(_request(cases))
    assert not e.value.retryable and g.requests == 1 and g.spent_usd > 0


@pytest.mark.parametrize("body", [b'{"content": "x"}', b"{}"])
def test_malformed_messages_bodies(cases, tmp_path, body):
    g = _guard(tmp_path)
    p = LiveProvider(_model("messages_api"), g, lambda *a: (200, body, {}), env={"FAKE_KEY_A": "k"})
    with pytest.raises(ProviderError, match="malformed"):
        p.complete(_request(cases))


def test_missing_usage_is_charged_at_upper_bound(cases, tmp_path):
    g = _guard(tmp_path)
    body = json.dumps({"choices": [{"message": {"content": None}}], "usage": {"prompt_tokens": "x"}}).encode()
    rep = LiveProvider(_model(), g, lambda *a: (200, body, {}), env={"FAKE_KEY_A": "k"}).complete(_request(cases))
    assert rep.cost_is_estimate and rep.raw_text == "" and rep.output_tokens == 400
    assert g.spent_usd == pytest.approx(live_mod.estimate_request_cost(_model(), _request(cases)))


def test_http_4xx_is_not_retried_and_key_is_redacted(cases, tmp_path):
    g = _guard(tmp_path)
    p = LiveProvider(_model(), g, lambda *a: (401, b"bad key k-SECRET-123", {}), env={"FAKE_KEY_A": "k-SECRET-123"})
    with pytest.raises(ProviderError) as e:
        p.complete(_request(cases))
    assert not e.value.retryable and "k-SECRET-123" not in str(e.value) and "[REDACTED]" in str(e.value)
    assert g.spent_usd == 0 and g.requests == 1


def test_missing_api_key_sends_nothing(cases, tmp_path):
    t = FakeTransport()
    g = _guard(tmp_path)
    with pytest.raises(ProviderError, match="FAKE_KEY_A"):
        LiveProvider(_model(), g, t, env={}).complete(_request(cases))
    assert t.calls == [] and g.requests == 0
    local = _model().model_copy(update={"base_url": "http://localhost:8000/v1"})
    LiveProvider(local, g, t, env={}).complete(_request(cases))  # local servers may run without a key
    assert len(t.calls) == 1


def test_unknown_adapter_and_unpriced_model_rejected(tmp_path):
    with pytest.raises(ValueError, match="adapter"):
        LiveProvider(_model().model_copy(update={"adapter": "vendor_x"}), _guard(tmp_path))
    with pytest.raises(ValueError, match="pricing"):
        LiveProvider(_model().model_copy(update={"usd_per_mtok_input": 0}), _guard(tmp_path))
    assert LiveProvider(_model(), _guard(tmp_path)).simulated is False  # only the real transport is "live"


# --------------------------------------------------------------------------- timeouts


def test_transport_timeout_is_retryable_and_charged(cases, tmp_path):
    def slow(url, headers, body, timeout):
        assert timeout == 3.0
        raise TimeoutError("timed out")

    g = _guard(tmp_path, request_timeout_s=3.0)
    with pytest.raises(ProviderError) as e:
        LiveProvider(_model(), g, slow, env={"FAKE_KEY_A": "k"}).complete(_request(cases))
    assert e.value.retryable and g.requests == 1 and g.spent_usd > 0

    def dropped(*a):
        raise ProviderError("connection reset", retryable=True)

    with pytest.raises(ProviderError, match="connection reset"):
        LiveProvider(_model(), g, dropped, env={"FAKE_KEY_A": "k"}).complete(_request(cases))
    assert g.requests == 2


def test_urllib_transport_maps_timeouts_without_network(monkeypatch):
    calls = []

    def fake_urlopen(req, timeout):
        calls.append(timeout)
        raise TimeoutError("read timed out")

    monkeypatch.setattr(live_mod.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(ProviderError, match="timed out") as e:
        urllib_transport("https://fake.invalid", {}, b"{}", 2.5)
    assert e.value.retryable and calls == [2.5]

    def url_timeout(req, timeout):
        raise urllib.error.URLError(TimeoutError("slow"))

    monkeypatch.setattr(live_mod.urllib.request, "urlopen", url_timeout)
    with pytest.raises(ProviderError, match="timed out"):
        urllib_transport("https://fake.invalid", {}, b"{}", 1)

    def refused(req, timeout):
        raise urllib.error.URLError(ConnectionRefusedError("refused"))

    monkeypatch.setattr(live_mod.urllib.request, "urlopen", refused)
    with pytest.raises(ProviderError, match="transport error"):
        urllib_transport("https://fake.invalid", {}, b"{}", 1)


def test_urllib_transport_success_and_http_error_without_network(monkeypatch):
    class Resp:
        status = 200
        headers: ClassVar[dict[str, str]] = {"x": "1"}

        def read(self):
            return b"ok"

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(live_mod.urllib.request, "urlopen", lambda req, timeout: Resp())
    assert urllib_transport("https://fake.invalid", {}, b"{}", 1) == (200, b"ok", {"x": "1"})

    def http_error(req, timeout):
        import io

        raise urllib.error.HTTPError("https://fake.invalid", 429, "slow down", {"Retry-After": "3"}, io.BytesIO(b"x"))

    monkeypatch.setattr(live_mod.urllib.request, "urlopen", http_error)
    status, body, headers = urllib_transport("https://fake.invalid", {}, b"{}", 1)
    assert status == 429 and body == b"x" and headers["Retry-After"] == "3"


# --------------------------------------------------------------------------- rate limiting


class FakeClock:
    def __init__(self):
        self.t = 1000.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.sleeps.append(s)
        self.t += s


def test_min_interval_pacing(tmp_path):
    clk = FakeClock()
    g = LiveGuard(
        LiveLimits(max_cost_usd=1, max_requests=10, min_interval_s=2.0),
        tmp_path / "STOP",
        clock=clk,
        sleep=clk.sleep,
        env={},
    )
    g.before_request(0.0)
    assert clk.sleeps == []  # first request is not delayed
    clk.t += 0.5
    g.before_request(0.0)
    assert clk.sleeps == [pytest.approx(1.5)]
    clk.t += 5
    g.before_request(0.0)
    assert len(clk.sleeps) == 1


def test_retry_after_is_honoured_and_capped(cases, tmp_path):
    clk = FakeClock()
    g = LiveGuard(
        LiveLimits(max_cost_usd=1, max_requests=10, min_interval_s=0, max_retry_after_s=30),
        tmp_path / "STOP",
        clock=clk,
        sleep=clk.sleep,
        env={},
    )
    responses = iter(
        [
            (429, b"", {"Retry-After": "12"}),
            (503, b"", {"retry-after": "9999"}),
            (429, b"", {"Retry-After": "garbage"}),
            (200, FakeTransport.ok_body("x/chat/completions", {"messages": [{"content": "p"}]}), {}),
        ]
    )
    p = LiveProvider(_model(), g, lambda *a: next(responses), env={"FAKE_KEY_A": "k"})
    resp = review(
        p,
        "fake",
        authorized_view(cases[0], EvidenceAccess.PRIMARY),
        request_id="r",
        temperature=0,
        max_output_tokens=50,
        seed=None,
        context={},
        max_retries=3,
    )
    assert resp.status == "ok" and resp.attempts == 4
    assert clk.sleeps == [pytest.approx(12.0), pytest.approx(30.0)]  # capped at max_retry_after_s
    assert g.requests == 4


def test_parse_retry_after_forms():
    from datetime import UTC, datetime

    now = datetime(2026, 12, 1, 12, 0, 0, tzinfo=UTC)
    assert parse_retry_after("5") == 5.0
    assert parse_retry_after("Tue, 01 Dec 2026 12:00:30 GMT", now) == pytest.approx(30.0)
    assert parse_retry_after("Tue, 01 Dec 2026 11:00:00 GMT", now) == 0.0
    assert parse_retry_after("2026-12-01 12:00:30", now) is None  # naive non-HTTP date: unusable
    assert parse_retry_after("soon") is None and parse_retry_after(None) is None
    assert parse_retry_after("nan") == 0.0 and parse_retry_after("-4") == 0.0


# --------------------------------------------------------------------------- budget & request ceilings


def test_guard_ceilings_reserve_upper_bound(tmp_path):
    g = _guard(tmp_path, max_cost_usd=0.01, max_requests=3)
    g.before_request(0.004)
    g.after_request(0.004)
    g.before_request(0.006)  # exactly reaches the ceiling: allowed
    g.after_request(0.006)
    with pytest.raises(BudgetExceeded, match="cost ceiling"):
        g.before_request(1e-9)
    g2 = _guard(tmp_path, max_requests=2)
    for _ in range(2):
        g2.before_request(0)
        g2.after_request(0)
    with pytest.raises(BudgetExceeded, match="request ceiling"):
        g2.before_request(0)


def test_request_ceiling_mid_run_stops_and_sends_nothing_more(lab, capsys):
    def policy(n, url, payload):
        return (500, b"", {}) if n <= 6 else None

    _set_limits(lab, max_requests=EXPECTED_CALLS + 2)
    t = FakeTransport(policy)
    assert run_live(_args(lab), transport=t, env=ENV, guard_factory=_no_sleep_guard([])) == 3
    run_dir = _only_run(lab)
    assert len(t.calls) == EXPECTED_CALLS + 2  # retries consumed the headroom; never one more
    assert not (run_dir / "manifest.json").exists()
    assert json.loads((run_dir / IDENTITY_NAME).read_text())["status"] == "stopped"
    assert not (run_dir / LOCK_NAME).exists()
    assert "Resume with" in capsys.readouterr().out


def test_cost_ceiling_mid_run_when_provider_bills_more_than_estimated(lab):
    def policy(n, url, payload):
        body = json.loads(FakeTransport.ok_body(url, payload))
        body["usage"] = {
            "prompt_tokens": 60_000,
            "completion_tokens": 400,
            "input_tokens": 60_000,
            "output_tokens": 400,
        }
        return 200, json.dumps(body).encode(), {}

    _set_limits(lab, max_cost_usd=0.5)
    t = FakeTransport(policy)
    assert run_live(_args(lab), transport=t, env=ENV) == 3
    charged, sent = Checkpoint(_only_run(lab) / CHECKPOINT_NAME).totals
    assert sent == len(t.calls) < EXPECTED_CALLS
    one_call_max = (60_000 * 2.0 + 400 * 8.0) / 1e6
    assert charged <= 0.5 + one_call_max  # overshoot bounded by one request's under-estimate


def test_budget_is_cumulative_across_resume(lab):
    def stop_after(n, url, payload):
        if n == 10:
            (_only_run(lab) / "STOP").write_text("")
        return None

    _set_limits(lab, max_requests=EXPECTED_CALLS)  # exactly enough, no headroom for retries
    assert run_live(_args(lab), transport=FakeTransport(stop_after), env=ENV) == 3
    run_dir = _only_run(lab)
    assert Checkpoint(run_dir / CHECKPOINT_NAME).totals[1] == 10
    (run_dir / "STOP").unlink()
    # Second session: the first three requests fail and need retries. If counters restarted at
    # zero this session could send 16 more; because they are cumulative it may send only 6.
    t2 = FakeTransport(lambda n, url, payload: (500, b"", {}) if n <= 3 else None)
    assert run_live(_args(lab, resume=run_dir), transport=t2, env=ENV, guard_factory=_no_sleep_guard([])) == 3
    assert len(t2.calls) == EXPECTED_CALLS - 10
    assert Checkpoint(run_dir / CHECKPOINT_NAME).totals[1] == EXPECTED_CALLS
    # Limits are part of the run identity: they cannot be raised mid-run.
    _set_limits(lab, max_requests=100)
    with pytest.raises(ValueError, match="providers_fingerprint"):
        run_live(_args(lab, resume=run_dir), transport=FakeTransport(), env=ENV)


def test_guard_resume_from_restores_counters(lab):
    g = LiveGuard(LiveLimits(max_cost_usd=1, max_requests=5, min_interval_s=0), lab["root"] / "STOP", env={})
    g.resume_from(0.999, 5)
    with pytest.raises(BudgetExceeded):
        g.before_request(0.0)


# --------------------------------------------------------------------------- emergency stop, checkpoint, resume


def _reference_records(lab_root: Path, run_dir: Path) -> list[dict[str, Any]]:
    keep = (
        "request_id",
        "condition",
        "case_id",
        "reviewer_index",
        "status",
        "verdict",
        "confidence",
        "attempts",
        "input_tokens",
        "output_tokens",
        "cost_usd",
        "raw_response",
    )
    return [{k: r[k] for k in keep} for r in read_jsonl(run_dir / "reviewer_records.jsonl")]


def test_emergency_stop_checkpoint_and_resume_without_duplicates(lab, tmp_path_factory):
    # Reference: an uninterrupted fake run in a separate output root.
    ref_t = FakeTransport()
    ref_lab = {**lab, "out": tmp_path_factory.mktemp("ref")}
    assert run_live(_args(ref_lab), transport=ref_t, env=ENV) == 0
    ref_dir = next((ref_lab["out"] / "live").iterdir())

    def stop_after(n, url, payload):
        if n == 7:
            (_only_run(lab) / "STOP").write_text("")
        return None

    t1 = FakeTransport(stop_after)
    assert run_live(_args(lab), transport=t1, env=ENV) == 3
    run_dir = _only_run(lab)
    assert len(t1.calls) == 7  # the 8th request was never sent
    ck = Checkpoint(run_dir / CHECKPOINT_NAME)
    assert len(ck.entries) == 7 and ck.totals[1] == 7
    assert not (run_dir / "manifest.json").exists() and not (run_dir / "reviewer_records.jsonl").exists()
    ident = json.loads((run_dir / IDENTITY_NAME).read_text())
    assert ident["status"] == "stopped" and "emergency stop" in ident["reason"]

    (run_dir / "STOP").unlink()
    t2 = FakeTransport()
    assert run_live(_args(lab, resume=run_dir), transport=t2, env=ENV) == 0
    assert len(t2.calls) == EXPECTED_CALLS - 7  # resumed: completed calls replayed, not re-sent
    sent = t1.keys() + t2.keys()
    assert len(sent) == len(ref_t.keys()) and sorted(sent) == sorted(ref_t.keys())
    assert _reference_records(lab["root"], run_dir) == _reference_records(lab["root"], ref_dir)
    man = load_run(run_dir)["manifest"]
    assert man["live_requests_sent"] == EXPECTED_CALLS


def test_emergency_stop_by_environment_and_signal(cases, tmp_path):
    g = LiveGuard(
        LiveLimits(max_cost_usd=1, max_requests=5, min_interval_s=0), tmp_path / "STOP", env={"SOL_EMERGENCY_STOP": "1"}
    )
    with pytest.raises(EmergencyStop):
        g.before_request(0)
    g2 = _guard(tmp_path)
    previous = signal.getsignal(signal.SIGINT)
    restore = g2.install_signal_handler()
    try:
        os.kill(os.getpid(), signal.SIGINT)
        with pytest.raises(EmergencyStop):
            g2.before_request(0)
    finally:
        restore()
    assert signal.getsignal(signal.SIGINT) is previous
    g3 = _guard(tmp_path)
    g3.request_stop()
    with pytest.raises(EmergencyStop):
        g3.check_stop()


def test_stop_requested_during_pacing_wait_is_honoured(tmp_path):
    clk = FakeClock()
    g = LiveGuard(
        LiveLimits(max_cost_usd=1, max_requests=10, min_interval_s=5),
        tmp_path / "STOP",
        clock=clk,
        sleep=lambda s: (clk.sleep(s), (tmp_path / "STOP").write_text("")),
        env={},
    )
    g.before_request(0)
    with pytest.raises(EmergencyStop):
        g.before_request(0)


def test_charged_failures_are_replayed_not_resent(cases, tmp_path):
    g = _guard(tmp_path)
    t = FakeTransport(lambda n, url, payload: (500, b"", {}))
    ck = Checkpoint(tmp_path / "ck.jsonl")
    p = CheckpointingProvider(LiveProvider(_model(), g, t, env={"FAKE_KEY_A": "k"}), ck, g)
    with pytest.raises(ProviderError):
        p.complete(_request(cases))
    assert len(t.calls) == 1 and ck.entries["r1#1"]["kind"] == "error"
    ck2 = Checkpoint(tmp_path / "ck.jsonl")
    p2 = CheckpointingProvider(LiveProvider(_model(), g, t, env={"FAKE_KEY_A": "k"}), ck2, g)
    with pytest.raises(ProviderError, match="HTTP 500"):
        p2.complete(_request(cases))
    assert len(t.calls) == 1 and p2.replayed == 1


def test_uncharged_failures_are_not_checkpointed(cases, tmp_path):
    g = _guard(tmp_path)
    ck = Checkpoint(tmp_path / "ck.jsonl")
    p = CheckpointingProvider(LiveProvider(_model(), g, FakeTransport(), env={}), ck, g)
    with pytest.raises(ProviderError, match="not set"):
        p.complete(_request(cases))
    assert ck.entries == {} and not (tmp_path / "ck.jsonl").exists()


def test_interrupted_final_checkpoint_line_is_discarded_and_request_repeated(lab, capsys):
    def stop_after(n, url, payload):
        if n == 5:
            (_only_run(lab) / "STOP").write_text("")
        return None

    assert run_live(_args(lab), transport=FakeTransport(stop_after), env=ENV) == 3
    run_dir = _only_run(lab)
    path = run_dir / CHECKPOINT_NAME
    data = path.read_bytes()
    last_nl = data.rstrip(b"\n").rfind(b"\n")
    path.write_bytes(data[: last_nl + 1] + data[last_nl + 1 : last_nl + 40])  # truncated mid-write
    (run_dir / "STOP").unlink()
    t2 = FakeTransport()
    assert run_live(_args(lab, resume=run_dir), transport=t2, env=ENV) == 0
    assert len(t2.calls) == EXPECTED_CALLS - 4  # the half-written request is repeated once
    assert "discarded one incomplete final line" in capsys.readouterr().out


def test_complete_final_line_without_newline_is_kept(tmp_path, cases):
    g = _guard(tmp_path)
    ck = Checkpoint(tmp_path / "ck.jsonl")
    CheckpointingProvider(LiveProvider(_model(), g, FakeTransport(), env={"FAKE_KEY_A": "k"}), ck, g).complete(
        _request(cases)
    )
    path = tmp_path / "ck.jsonl"
    path.write_bytes(path.read_bytes().rstrip(b"\n"))
    ck2 = Checkpoint(path)
    assert "r1#1" in ck2.entries and not ck2.discarded_partial_line and path.read_bytes().endswith(b"\n")


def test_tampered_or_corrupt_checkpoint_is_refused(lab):
    def stop_after(n, url, payload):
        if n == 3:
            (_only_run(lab) / "STOP").write_text("")
        return None

    assert run_live(_args(lab), transport=FakeTransport(stop_after), env=ENV) == 3
    run_dir = _only_run(lab)
    (run_dir / "STOP").unlink()
    path = run_dir / CHECKPOINT_NAME
    lines = path.read_text().splitlines()
    row = json.loads(lines[0])
    row["charged_usd"] = 0.0  # edit without recomputing the hash
    path.write_text("\n".join([json.dumps(row), *lines[1:]]) + "\n")
    t = FakeTransport()
    with pytest.raises(CheckpointCorrupt, match="hash mismatch"):
        run_live(_args(lab, resume=run_dir), transport=t, env=ENV)
    path.write_text("\n".join(["{not json", *lines[1:]]) + "\n")
    with pytest.raises(CheckpointCorrupt, match="not valid JSON"):
        run_live(_args(lab, resume=run_dir), transport=t, env=ENV)
    assert t.calls == [] and not (run_dir / LOCK_NAME).exists()


def test_resume_refused_when_config_changes_or_identity_missing(lab):
    def stop_after(n, url, payload):
        if n == 2:
            (_only_run(lab) / "STOP").write_text("")
        return None

    assert run_live(_args(lab), transport=FakeTransport(stop_after), env=ENV) == 3
    run_dir = _only_run(lab)
    (run_dir / "STOP").unlink()
    cfg = json.loads(lab["config"].read_text())
    cfg["sampling"]["temperature"] = 0.1
    lab["config"].write_text(json.dumps(cfg))
    with pytest.raises(ValueError, match="config_hash"):
        run_live(_args(lab, resume=run_dir), transport=FakeTransport(), env=ENV)
    (run_dir / IDENTITY_NAME).unlink()
    with pytest.raises(ValueError, match=r"live_run\.json"):
        run_live(_args(lab, resume=run_dir), transport=FakeTransport(), env=ENV)


def test_record_integrity_detects_edits_after_completion(lab):
    assert run_live(_args(lab), transport=FakeTransport(), env=ENV) == 0
    run_dir = _only_run(lab)
    man = json.loads((run_dir / "manifest.json").read_text())
    assert all(verify_content_hashes(run_dir, man).values())
    p = run_dir / "decisions.jsonl"
    os.chmod(p, 0o644)
    p.write_text(p.read_text().replace('"accept"', '"reject"', 1))
    assert verify_content_hashes(run_dir, man)["decisions.jsonl"] is False
    assert load_run(run_dir)["integrity_ok"] is False


def test_unexpected_exception_marks_run_failed_and_releases_lock(lab):
    def boom(n, url, payload):
        raise RuntimeError("bug in transport")

    with pytest.raises(RuntimeError, match="bug in transport"):
        run_live(_args(lab), transport=FakeTransport(boom), env=ENV)
    run_dir = _only_run(lab)
    assert json.loads((run_dir / IDENTITY_NAME).read_text())["status"] == "failed"
    assert not (run_dir / LOCK_NAME).exists()


# --------------------------------------------------------------------------- concurrency


def test_concurrent_execution_is_refused(lab):
    def stop_after(n, url, payload):
        if n == 2:
            (_only_run(lab) / "STOP").write_text("")
        return None

    assert run_live(_args(lab), transport=FakeTransport(stop_after), env=ENV) == 3
    run_dir = _only_run(lab)
    (run_dir / "STOP").unlink()
    t = FakeTransport()
    with RunLock(run_dir), pytest.raises(ConcurrentRunError, match="Another process"):
        run_live(_args(lab, resume=run_dir), transport=t, env=ENV)
    assert t.calls == []
    assert run_live(_args(lab, resume=run_dir), transport=t, env=ENV) == 0  # lock released


def test_run_lock_is_exclusive_across_threads(tmp_path):
    results: list[str] = []
    barrier = threading.Barrier(8)
    held = threading.Event()
    release = threading.Event()

    def worker():
        barrier.wait()
        try:
            with RunLock(tmp_path):
                results.append("acquired")
                held.set()
                release.wait(5)
        except ConcurrentRunError:
            results.append("refused")

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for th in threads:
        th.start()
    held.wait(5)
    import time

    time.sleep(0.2)
    release.set()
    for th in threads:
        th.join()
    assert results.count("acquired") == 1 and results.count("refused") == 7
    assert not (tmp_path / LOCK_NAME).exists()


def test_stale_lock_requires_manual_removal(tmp_path):
    (tmp_path / LOCK_NAME).write_text("pid=1 host=old since=yesterday\n")
    with pytest.raises(ConcurrentRunError, match="pid=1"), RunLock(tmp_path):
        pass
    assert (tmp_path / LOCK_NAME).exists()  # never deleted automatically
