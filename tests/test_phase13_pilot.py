"""Live-pilot configuration with FAKE transports only (W9 code). No live call is authorised.

Every provider here is a local function; no socket is opened (the suite-wide guard in
conftest.py fails any connection attempt). Runs are written to pytest temp dirs and are
labelled SIMULATED by the code under test.
"""

from __future__ import annotations

import argparse
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from oversight_lab import pilot as pl
from oversight_lab.experiment import load_config
from oversight_lab.live_runner import estimate, run_live
from oversight_lab.providers.base import ProviderRequest
from oversight_lab.providers.live import LiveGuard, LiveLimits, LiveModelConfig, assert_live_authorized
from oversight_lab.schemas import EvidenceAccess, authorized_view

EXAMPLE = Path(__file__).resolve().parent.parent / "docs" / "examples" / "pilot_block_example.json"
TODAY = date(2026, 12, 1)
ENV = {"SOL_LIVE_AUTHORIZED": "yes", "FAKE_KEY_A": "sk-test-FAKE-A", "FAKE_KEY_B": "sk-test-FAKE-B"}


def _example() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(EXAMPLE.read_text(encoding="utf-8"))["pilot"]
    return data


def _pilot(**kw: Any) -> pl.PilotConfig:
    return pl.PilotConfig.model_validate({**_example(), **kw})


def test_example_block_is_labelled_not_authorized_and_valid():
    raw = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    assert "NOT AUTHORIZED" in raw["_comment"]
    p = _pilot()
    assert p.authorization == "NOT AUTHORIZED - planning only" and p.price_max_age_days == 7
    with pytest.raises(ValidationError):
        _pilot(authorization="authorized")


def test_config_validation_errors():
    ex = _example()
    with pytest.raises(ValidationError, match="unknown models"):
        _pilot(pool={**ex["pool"], "X": {"evidence": "primary", "members": ["zeta"]}})
    with pytest.raises(ValidationError, match="must name a pilot model"):
        _pilot(evidence_blind_control={"enabled": True, "model": "zeta"})
    with pytest.raises(ValidationError):
        _pilot(
            models={
                **ex["models"],
                "alpha": {**ex["models"]["alpha"], "sampling": {"max_output_tokens_including_reasoning": 0}},
            }
        )
    assert pl.parse_pilot({}) is None


def test_price_freshness_refuses_stale_and_future_dates():
    p = _pilot()
    ok = pl.check_price_freshness(p, TODAY + timedelta(days=7))
    assert ok["age_days"] == {"alpha": 7, "beta": 7}
    with pytest.raises(pl.StalePrices, match="older than 7 days"):
        pl.check_price_freshness(p, TODAY + timedelta(days=8))
    with pytest.raises(pl.StalePrices, match="future"):
        pl.check_price_freshness(p, TODAY - timedelta(days=1))


def test_response_pool_assembly_is_deterministic_and_records_reuse():
    p = _pilot()
    a = pl.pool_assembly(p)
    assert a == pl.pool_assembly(_pilot()) and len(a["sha256"]) == 64
    assert a["mapping"]["A"] == ["alpha|primary|r1"]
    assert a["mapping"]["B_alpha"] == [f"alpha|primary|r{k}" for k in range(1, 6)]
    assert a["mapping"]["EVIDENCE_BLIND"] == ["alpha|none|r1"]
    assert a["shared_slots"]["alpha|primary|r1"] == ["A", "B_alpha", "C_2"]
    assert a["shared_slots"]["alpha|primary_and_independent|r1"] == ["D", "D5", "F"]
    d = pl.pool_assembly(_pilot(reuse="disjoint"))
    assert d["shared_slots"] == {} and d["mapping"]["C_2"][0] == "alpha|primary|r7"
    assert d["sha256"] != a["sha256"]
    with pytest.raises(ValueError, match="too small"):
        pl.pool_assembly(_pilot(replicates=4))


def test_planned_vs_ceiling_and_manifest_block():
    p = _pilot()
    est = pl.planned_vs_ceiling(
        p, n_cases=10, trials=3, usd_per_call={"alpha": 0.001, "beta": 0.002}, limits_ceiling_usd=0.5
    )
    # unique slots: alpha primary r1-r5, alpha p+i r1-r5, alpha none r1, beta primary r1 -> 11 + 1 slots
    assert est["planned_calls"] == 12 * 30 and est["calls_without_pooling"] == 16 * 30
    assert est["planned_usd_upper_bound"] == pytest.approx(11 * 30 * 0.001 + 30 * 0.002)
    assert est["ceiling_usd"] == 0.5 and est["within_ceiling"]
    assert not pl.planned_vs_ceiling(p, 1000, 3, {"alpha": 0.01, "beta": 0.01})["within_ceiling"]
    man = pl.pilot_manifest(p, {"x": 1})
    assert man["per_model_sampling"]["beta"]["temperature"] is None
    assert man["price_sources"]["alpha"]["read_on"] == "2026-12-01" and man["price_freshness"] == {"x": 1}
    assert man["response_pool_assembly"]["sha256"] == pl.pool_assembly(p)["sha256"]


def test_evidence_blind_view_has_no_evidence(cases):
    v = pl.evidence_blind_view(cases[0])
    assert v.evidence == [] and v.candidate_answer == cases[0].candidate.answer


class Fake:
    def __init__(self, model: str | None = "fake-returned-2026", reasoning: int | None = 77):
        self.calls: list[dict[str, Any]] = []
        self.model, self.reasoning = model, reasoning

    def __call__(self, url: str, headers: dict[str, str], body: bytes, timeout: float):
        payload = json.loads(body)
        self.calls.append(payload)
        text = json.dumps({"verdict": "accept", "confidence": 0.7, "flagged_claims": []})
        if url.endswith("/chat/completions"):
            out: dict[str, Any] = {
                "choices": [{"message": {"content": text}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            }
            if self.reasoning is not None:
                out["usage"]["completion_tokens_details"] = {"reasoning_tokens": self.reasoning}
        else:
            out = {"content": [{"type": "text", "text": text}], "usage": {"input_tokens": 10, "output_tokens": 5}}
        if self.model is not None:
            out["model"] = self.model
        return 200, json.dumps(out).encode(), {}


def _mcfg(adapter: str = "chat_completions") -> LiveModelConfig:
    return LiveModelConfig(
        adapter=adapter,
        model_id="fake",
        base_url="https://fake.invalid/v1",
        api_key_env="FAKE_KEY_A",
        usd_per_mtok_input=1.0,
        usd_per_mtok_output=4.0,
    )


def _req(cases: Any, **kw: Any) -> ProviderRequest:
    v = authorized_view(cases[0], EvidenceAccess.PRIMARY)
    return ProviderRequest(request_id="r1", model_id="fake", system_prompt="s", user_prompt="u", view=v, seed=5, **kw)


def test_pilot_provider_sends_per_model_sampling_and_logs_reply_metadata(cases, tmp_path):
    guard = LiveGuard(LiveLimits(max_cost_usd=1.0, max_requests=10, min_interval_s=0.0), tmp_path / "STOP", env={})
    fake = Fake()
    beta = pl.Sampling(temperature=None, reasoning_effort="low", max_output_tokens_including_reasoning=2000)
    prov = pl.PilotLiveProvider(_mcfg(), guard, fake, ENV, sampling=beta)
    assert prov.simulated
    prov.complete(_req(cases))
    body = fake.calls[0]
    assert "temperature" not in body and body["reasoning_effort"] == "low" and body["max_tokens"] == 2000
    assert "seed" not in body
    log = prov.request_log[0]
    assert log["returned_model"] == "fake-returned-2026" and log["reasoning_tokens"] == 77
    assert log["sent"]["max_tokens"] == 2000 and "messages" not in log["sent"]
    assert guard.spent_usd > 0
    alpha = pl.Sampling(temperature=0.2, max_output_tokens_including_reasoning=300, seed_supported=True)
    fake2 = Fake(model=None, reasoning=None)
    p2 = pl.PilotLiveProvider(_mcfg(), guard, fake2, ENV, sampling=alpha)
    p2.complete(_req(cases))
    assert fake2.calls[0]["temperature"] == 0.2 and fake2.calls[0]["seed"] == 5
    assert p2.request_log[0]["returned_model"] is None and p2.request_log[0]["reasoning_tokens"] is None


def test_pilot_provider_refuses_reasoning_effort_on_messages_format(cases, tmp_path):
    guard = LiveGuard(LiveLimits(max_cost_usd=1.0, max_requests=10, min_interval_s=0.0), tmp_path / "STOP", env={})
    s = pl.Sampling(reasoning_effort="low", max_output_tokens_including_reasoning=100)
    prov = pl.PilotLiveProvider(_mcfg("messages_api"), guard, Fake(), ENV, sampling=s)
    with pytest.raises(ValueError, match="reasoning_effort"):
        prov.complete(_req(cases))
    assert guard.requests == 0 and prov.request_log == []
    ok = pl.PilotLiveProvider(
        _mcfg("messages_api"), guard, Fake(), ENV, sampling=pl.Sampling(max_output_tokens_including_reasoning=100)
    )
    ok.complete(_req(cases))
    assert ok.request_log[0]["sent"]["max_tokens"] == 100


# --------------------------------------------------------------------------- run_live with a pilot block


@pytest.fixture()
def pilot_lab(tmp_path: Path, make_live_lab: Any) -> dict[str, Any]:
    lab: dict[str, Any] = make_live_lab(tmp_path)
    cfg = lab["cfg"]
    ex = _example()
    ex["models"]["beta"]["sampling"]["reasoning_effort"] = None
    ex["pool"] = {
        "A": {"evidence": "primary", "members": ["alpha"]},
        "C": {"evidence": "primary", "members": ["alpha", "beta"]},
    }
    cfg["pilot"] = ex
    lab["config"].write_text(json.dumps(cfg))
    return lab


def _args(lab: dict[str, Any]) -> argparse.Namespace:
    return argparse.Namespace(
        config=str(lab["config"]),
        providers=str(lab["providers"]),
        output_root=str(lab["out"]),
        authorize_live=True,
        resume=None,
    )


def _fake_live() -> Fake:
    return Fake()


def test_authorisation_controls_are_unchanged():
    with pytest.raises(PermissionError):
        assert_live_authorized(True, {"SOL_LIVE_AUTHORIZED": "yes", "GITHUB_ACTIONS": "true"})
    with pytest.raises(PermissionError):
        assert_live_authorized(True, {"SOL_LIVE_AUTHORIZED": "yes", "CI": "1"})
    with pytest.raises(PermissionError):
        assert_live_authorized(False, {"SOL_LIVE_AUTHORIZED": "yes"})
    with pytest.raises(PermissionError):
        assert_live_authorized(True, {})


def test_pilot_run_refuses_stale_prices_and_sends_nothing(pilot_lab, capsys):
    t = _fake_live()
    assert run_live(_args(pilot_lab), transport=t, env=ENV, today=TODAY + timedelta(days=8)) == 2
    assert t.calls == [] and not (pilot_lab["out"] / "live").exists()
    assert "older than 7 days" in capsys.readouterr().out


def test_pilot_run_refuses_reviewers_without_sampling_and_over_ceiling(pilot_lab, capsys):
    cfg = pilot_lab["cfg"]
    cfg["pilot"]["models"].pop("beta")
    cfg["pilot"]["pool"] = {"A": {"evidence": "primary", "members": ["alpha"]}}
    pilot_lab["config"].write_text(json.dumps(cfg))
    t = _fake_live()
    assert run_live(_args(pilot_lab), transport=t, env=ENV, today=TODAY) == 2
    assert "without pilot sampling" in capsys.readouterr().out
    cfg["pilot"]["models"]["beta"] = _example()["models"]["alpha"]
    cfg["pilot"]["ceiling_usd"] = 0.000001
    pilot_lab["config"].write_text(json.dumps(cfg))
    assert run_live(_args(pilot_lab), transport=t, env=ENV, today=TODAY) == 2
    assert "exceeds its ceiling" in capsys.readouterr().out and t.calls == []


def test_pilot_fake_run_records_sampling_prices_pool_and_order(pilot_lab, capsys):
    from oversight_lab.records import load_run

    t = _fake_live()
    assert run_live(_args(pilot_lab), transport=t, env=ENV, today=TODAY) == 0
    assert "pilot plan:" in capsys.readouterr().out
    assert all("temperature" not in c for c in t.calls if c["max_tokens"] == 2000)
    run_dir = next((pilot_lab["out"] / "live").iterdir())
    run = load_run(run_dir)
    man = run["manifest"]
    assert run["simulated"] and man["label"] == "SIMULATED"
    assert man["pilot_plan"]["authorization"] == "NOT AUTHORIZED - planning only"
    assert man["pilot_plan"]["per_model_sampling"]["beta"]["max_output_tokens_including_reasoning"] == 2000
    assert man["pilot_live"]["price_freshness"]["checked_on"] == "2026-12-01"
    logs = man["pilot_live"]["request_log"]
    assert set(logs) == {"alpha", "beta"} and sum(len(v) for v in logs.values()) == len(t.calls)
    assert {e["sent"]["max_tokens"] for e in logs["beta"]} == {2000}
    order = man["execution_order"]
    ids = [json.loads(x)["request_id"] for x in (run_dir / "reviewer_records.jsonl").read_text().splitlines()]
    import hashlib

    assert order["request_ids_sha256"] == hashlib.sha256("\n".join(ids).encode()).hexdigest()
    assert order["first"] == ids[0] and order["n_requests"] == len(ids)


def test_estimate_prints_planned_vs_ceiling(pilot_lab, capsys):
    a = argparse.Namespace(config=str(pilot_lab["config"]), providers=str(pilot_lab["providers"]))
    assert estimate(a) == 0
    assert "NOT AUTHORIZED - planning only" in capsys.readouterr().out
    cfg = pilot_lab["cfg"]
    cfg["pilot"]["ceiling_usd"] = 0.000001
    pilot_lab["config"].write_text(json.dumps(cfg))
    assert estimate(a) == 2
    assert "PILOT PLAN EXCEEDS ITS CEILING" in capsys.readouterr().out


def test_experiment_config_with_invalid_pilot_block_is_rejected(pilot_lab):
    cfg = pilot_lab["cfg"]
    cfg["pilot"]["authorization"] = "authorized"
    pilot_lab["config"].write_text(json.dumps(cfg))
    with pytest.raises(ValidationError):
        load_config(pilot_lab["config"])
