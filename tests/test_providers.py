from __future__ import annotations

import json
from pathlib import Path

import pytest

from oversight_lab.providers.base import ProviderError, ProviderRequest
from oversight_lab.providers.live import (
    BudgetExceeded,
    EmergencyStop,
    LiveGuard,
    LiveLimits,
    LiveModelConfig,
    LiveProvider,
    assert_live_authorized,
)
from oversight_lab.reviewers import parse_response, review
from oversight_lab.schemas import EvidenceAccess, authorized_view


def _cfg(adapter="chat_completions", price=1.0):
    return LiveModelConfig(
        adapter=adapter,
        model_id="test-model",
        base_url="https://example.invalid/v1",
        api_key_env="SOL_TEST_KEY",
        usd_per_mtok_input=price,
        usd_per_mtok_output=price,
    )


def _req(cases):
    v = authorized_view(cases[0], EvidenceAccess.PRIMARY)
    return ProviderRequest(request_id="r1", model_id="test-model", system_prompt="s", user_prompt="u", view=v)


def test_live_requires_explicit_authorisation():
    with pytest.raises(PermissionError):
        assert_live_authorized(True, {})
    with pytest.raises(PermissionError):
        assert_live_authorized(False, {"SOL_LIVE_AUTHORIZED": "yes"})
    assert_live_authorized(True, {"SOL_LIVE_AUTHORIZED": "yes"})


def test_live_rejects_missing_prices(tmp_path):
    guard = LiveGuard(LiveLimits(max_cost_usd=1, max_requests=1), tmp_path / "STOP")
    with pytest.raises(ValueError):
        LiveProvider(_cfg(price=0), guard)


def test_fake_transport_both_wire_formats(cases, tmp_path, monkeypatch):
    monkeypatch.setenv("SOL_TEST_KEY", "x")
    body_oa = {
        "choices": [{"message": {"content": '{"verdict":"accept","confidence":0.8}'}}],
        "usage": {"prompt_tokens": 100, "completion_tokens": 10},
    }
    body_an = {
        "content": [{"type": "text", "text": '{"verdict":"reject","confidence":0.7}'}],
        "usage": {"input_tokens": 100, "output_tokens": 10},
    }
    seen = []

    def transport(url, headers, body, timeout):
        seen.append((url, json.loads(body)))
        return 200, json.dumps(body_oa if "chat" in url else body_an).encode(), {}

    guard = LiveGuard(LiveLimits(max_cost_usd=1, max_requests=10, min_interval_s=0), tmp_path / "STOP")
    rep = LiveProvider(_cfg(), guard, transport).complete(_req(cases))
    # A fake transport is never live evidence: the reply is labelled simulated.
    assert rep.input_tokens == 100 and rep.simulated and rep.cost_usd == pytest.approx(110 / 1e6)
    rep2 = LiveProvider(_cfg("messages_api"), guard, transport).complete(_req(cases))
    assert "reject" in rep2.raw_text and seen[1][0].endswith("/v1/messages")
    assert guard.requests == 2


def test_guard_limits_and_emergency_stop(cases, tmp_path, monkeypatch):
    monkeypatch.setenv("SOL_TEST_KEY", "x")

    def transport(url, headers, body, timeout):
        return 200, json.dumps({"choices": [{"message": {"content": "{}"}}], "usage": {}}).encode(), {}

    guard = LiveGuard(LiveLimits(max_cost_usd=1, max_requests=1, min_interval_s=0), tmp_path / "STOP")
    p = LiveProvider(_cfg(), guard, transport)
    p.complete(_req(cases))
    with pytest.raises(BudgetExceeded):
        p.complete(_req(cases))
    guard2 = LiveGuard(LiveLimits(max_cost_usd=1e-9, max_requests=5, min_interval_s=0), tmp_path / "STOP")
    with pytest.raises(BudgetExceeded):
        LiveProvider(_cfg(), guard2, transport).complete(_req(cases))
    (tmp_path / "STOP").write_text("")
    guard3 = LiveGuard(LiveLimits(max_cost_usd=1, max_requests=5, min_interval_s=0), tmp_path / "STOP")
    with pytest.raises(EmergencyStop):
        LiveProvider(_cfg(), guard3, transport).complete(_req(cases))


def test_retry_then_failure_is_recorded(cases):
    class Flaky:
        name, simulated, calls = "flaky", True, 0

        def complete(self, req):
            self.calls += 1
            raise ProviderError("429", retryable=True)

    f = Flaky()
    resp = review(
        f,
        "m",
        authorized_view(cases[0], EvidenceAccess.PRIMARY),
        request_id="x",
        temperature=0,
        max_output_tokens=10,
        seed=None,
        context={},
        max_retries=2,
    )
    assert resp.status == "failure" and f.calls == 3 and resp.attempts == 3


def test_http_errors_map_to_retryable(cases, tmp_path, monkeypatch):
    monkeypatch.setenv("SOL_TEST_KEY", "x")
    guard = LiveGuard(LiveLimits(max_cost_usd=1, max_requests=10, min_interval_s=0), tmp_path / "STOP")
    p429 = LiveProvider(_cfg(), guard, lambda *a: (429, b"", {"retry-after": "2"}))
    with pytest.raises(ProviderError) as e:
        p429.complete(_req(cases))
    assert e.value.retryable and e.value.retry_after_s == 2
    p400 = LiveProvider(_cfg(), guard, lambda *a: (400, b"bad", {}))
    with pytest.raises(ProviderError) as e2:
        p400.complete(_req(cases))
    assert not e2.value.retryable


def test_parse_response_contract():
    assert (
        parse_response('text {"verdict":"reject","confidence":0.6,"flagged_claims":["c1"]} tail')["verdict"] == "reject"
    )
    for bad in (
        '{"verdict":"maybe","confidence":0.5}',
        '{"verdict":"accept","confidence":2}',
        "nothing",
        '{"verdict":"accept","confidence":0.5,"issues":"x"}',
    ):
        with pytest.raises(ValueError):
            parse_response(bad)


def test_example_provider_file_has_no_keys(root: Path):
    raw = (root / "configs" / "providers.example.json").read_text()
    assert "sk-" not in raw and "FILL-IN" in raw
