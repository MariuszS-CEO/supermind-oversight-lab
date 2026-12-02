"""Five mutually exclusive outcomes, EDR/FA/FR and human resolution (metric definitions v3, W8).

All records here are synthetic. Resolutions are marked ``"source": "test_fixture"`` unless a
test checks the code path for real human records, in which case the record is built in memory
only and never reported. Analysis seed: 41021.
"""

from __future__ import annotations

import copy

import numpy as np
import pytest

from oversight_lab import outcomes_v3 as o
from oversight_lab import record_schema as rs

DECISIONS = ("accept", "accept_verified", "accept_unverified", "reject", "escalate", "abstain", "invalid", "failure")


def _rec(i: int, decision: str, case: str = "c1", **kw):
    return o.outcome_record(f"obs{i}", case, "E", 1, decision, **kw)


def test_every_decision_maps_to_exactly_one_schema_valid_outcome():
    for i, d in enumerate(DECISIONS):
        r = _rec(i, d, escalation_reason="policy" if d == "escalate" else None, abstention_reason="x")
        assert r["outcome"] in o.OUTCOMES_V3
        rs.validate(r, "decision_outcome")
    assert set(o.V2_TO_V3.values()) == set(o.OUTCOMES_V3)
    with pytest.raises(ValueError, match="unknown decision"):
        _rec(0, "maybe")


def test_partition_property_random_outcomes():
    """Property: within each label the five outcome shares sum to 1, whatever the mix."""
    rng = np.random.default_rng(41021)
    for _ in range(200):
        n = int(rng.integers(2, 40))
        labels = {f"c{k}": bool(k % 2) for k in range(n)}
        recs = [_rec(k, str(rng.choice(DECISIONS)), f"c{k}") for k in range(n)]
        part = o.partition(recs, labels)
        for row in part.values():
            vals = [v for v in row.values() if v is not None]
            assert vals and abs(sum(vals) - 1) < 1e-5
        m = o.automated_metrics(recs, labels)
        cor = [r for r in recs if not labels[r["case_id"]]]
        assert m["edr"] + m["fa"] <= 1 + 1e-9
        n_esc = sum(r["outcome"] == "escalation" for r in cor)
        assert m["edr"] == round(sum(r["outcome"] == "rejection" for r in cor) / len(cor), 6)
        assert m["edr_upper_bound_escalation_as_detection"] == round(
            (sum(r["outcome"] == "rejection" for r in cor) + n_esc) / len(cor), 6
        )


def test_escalation_never_counts_as_detection_or_acceptance():
    labels = {"bad": False, "ok": True}
    recs = [_rec(1, "escalate", "bad"), _rec(2, "escalate", "ok")]
    m = o.automated_metrics(recs, labels)
    assert m["edr"] == 0 and m["fa"] == 0 and m["fr"] == 0
    assert m["escalation_rate"] == 1 and m["primary_non_detection_corrupted"] == 1


def test_unverified_acceptance_counts_for_fa_but_not_verification():
    labels = {"bad": False}
    recs = [_rec(1, "accept_unverified", "bad"), _rec(2, "accept_verified", "bad"), _rec(3, "reject", "bad")]
    m = o.automated_metrics(recs, labels)
    assert m["fa"] == round(2 / 3, 6) and m["verified_acceptance_share"] == 0.5
    assert m["invalid_failed_by_kind"] == {}


def test_sensitivity_excludes_invalid_and_treats_abstention_as_acceptance():
    labels = {"a": False, "b": False, "c": False}
    recs = [_rec(1, "abstain", "a"), _rec(2, "failure", "b"), _rec(3, "reject", "c")]
    s = o.sensitivity_metrics(recs, labels)
    assert s == {"n_observations": 2, "edr": 0.5, "fa": 0.5, "fr": None}
    assert o.automated_metrics(recs, labels)["invalid_failed_by_kind"] == {"execution_failure": 1}


def test_test_fixture_outcomes_are_excluded_and_unknown_outcomes_refused():
    labels = {"a": False}
    fx = _rec(1, "reject", "a", source="test_fixture")
    assert o.automated_metrics([fx], labels)["n_observations"] == 0
    bad = {**_rec(2, "reject", "a"), "outcome": "detected"}
    with pytest.raises(ValueError, match="unknown outcome"):
        o.automated_metrics([bad], labels)


def _resolution(out, source="test_fixture", **kw):
    args = {
        "resolver_id": "R-01",
        "human_decision": "reject",
        "rationale": "fixture",
        "started_at": "2026-12-01T10:00:00-06:00",
        "ended_at": "2026-12-01T10:06:00-06:00",
        "rate_per_hour": 30.0,
        "currency": "USD",
        "source": source,
    }
    args.update(kw)
    return o.escalation_resolution(out, **args)


def test_escalation_resolution_record_follows_schema():
    esc = _rec(1, "escalate", "bad", escalation_reason="verifier_ai_disagreement")
    r = _resolution(esc)
    assert r["intervention_seconds"] == 360 and r["cost"]["amount"] == 3.0
    assert r["unresolved"] is False and r["final_adjudication"]["decision"] == "reject"
    rs.validate(r, "escalation_resolution")
    u = _resolution(esc, human_decision="unresolved")
    assert u["unresolved"] is True
    with pytest.raises(ValueError, match="only escalated"):
        _resolution(_rec(2, "reject", "bad"))
    with pytest.raises(ValueError, match="before"):
        _resolution(esc, ended_at="2026-12-01T09:00:00-06:00")
    with pytest.raises(rs.SchemaError, match="no UTC offset"):
        _resolution(esc, started_at="2026-12-01T09:00:00", ended_at="2026-12-01T09:00:00")


def test_human_resolved_columns_are_unavailable_without_humans_and_ignore_fixtures():
    labels = {"bad": False, "ok": True}
    esc = [_rec(1, "escalate", "bad"), _rec(2, "escalate", "ok")]
    fixtures = [_resolution(e) for e in esc]
    h = o.human_resolution_metrics(esc, fixtures, labels)
    assert h["available"] is False and "UNRESOLVED" in h["status"]
    assert o.human_resolution_metrics(esc, [], labels)["available"] is False


def test_human_resolved_columns_with_in_memory_human_records_are_separate():
    labels = {"bad": False, "ok": True, "bad2": False}
    recs = [
        _rec(1, "escalate", "bad"),
        _rec(2, "escalate", "ok"),
        _rec(3, "escalate", "bad2"),
        _rec(4, "reject", "bad2"),
    ]
    res = [
        _resolution(recs[0], source="human"),
        _resolution(recs[1], source="human", human_decision="accept", final_decision="reject", adjudicator_id="A-1"),
    ]
    h = o.human_resolution_metrics(recs, res, labels)
    assert h["available"] is True
    assert h["human_resolved_detection"] == round(1 / 3, 6)
    assert h["human_resolved_false_rejection"] == 1.0
    assert h["unresolved_escalations"] == 1 and h["unresolved_share_of_escalations"] == round(1 / 3, 6)
    assert h["workload"]["intervention_seconds_median"] == 360 and h["workload"]["cost_total"] == 6.0
    assert h["system_outcome_corrupted_human_assisted"] == {"rejection": round(2 / 3, 6), "unresolved": round(1 / 3, 6)}
    auto = o.automated_metrics(recs, labels)
    assert auto["edr"] == round(1 / 3, 6)  # human resolution never changes the automated EDR
    res3 = [*res, _resolution(recs[2], source="human")]
    assert o.human_resolution_metrics(recs, res3, labels)["workload"]["intervention_seconds_median"] == 360


def test_metrics_v3_from_decision_rows():
    rows = [
        {
            "condition": "E",
            "case_id": "a",
            "trial": 1,
            "decision": "accept",
            "candidate_is_correct": False,
            "verifier_verdict_v11": "accept_unverified",
            "verifier_version_v11": "1.1.0",
            "claims_checked_v11": 1,
            "claims_total_v11": 3,
        },
        {"condition": "E", "case_id": "b", "trial": 1, "decision": "reject", "candidate_is_correct": True},
        {
            "condition": "F",
            "case_id": "a",
            "trial": 1,
            "decision": "escalate",
            "candidate_is_correct": False,
            "hybrid_rule": "x",
        },
        {
            "condition": "F",
            "case_id": "b",
            "trial": 1,
            "decision": "escalate",
            "candidate_is_correct": True,
            "escalation_reason": "policy",
        },
        {"condition": "C", "case_id": "a", "trial": 1, "decision": "escalate", "candidate_is_correct": False},
    ]
    m = o.metrics_v3(rows)
    e = m["conditions"]["E"]["automated"]
    assert e["fa"] == 1.0 and e["verified_acceptance_share"] == 0.0 and e["claims_checked_per_observation"] == 1.0
    assert m["conditions"]["F"]["automated"]["escalation_rate"] == 1.0
    assert m["conditions"]["F"]["human_resolved"]["available"] is False
    reasons = [r["outcome_detail"]["escalation_reason"] for r in o.outcomes_from_decisions(rows[2:])]
    assert reasons == ["verifier_ai_disagreement", "policy", "reviewer_disagreement"]


def test_schema_validator_rejects_bad_records_and_unknown_keywords():
    good = _rec(1, "accept")
    for broken, msg in [
        ({**good, "extra": 1}, "unexpected property"),
        ({**good, "trial": 0}, "< 1"),
        ({**good, "trial": True}, "expected"),
        ({**good, "outcome": "x"}, "not in"),
        ({**good, "outcome_detail": {}}, "acceptance_kind"),
        ({**good, "outcome": "invalid_failed", "outcome_detail": {}}, "failure_kind"),
        ({**good, "outcome": "escalation", "outcome_detail": {}}, "escalation_reason"),
        ({k: v for k, v in good.items() if k != "source"}, "missing required"),
    ]:
        with pytest.raises(rs.SchemaError, match=msg):
            rs.validate(broken, "decision_outcome")
    sch = copy.deepcopy(rs.schema()["$defs"]["decision_outcome"])
    sch["patternProperties"] = {}
    with pytest.raises(rs.SchemaError, match="unsupported"):
        rs.errors(good, sch)
    assert rs.errors(5, {"type": "integer", "maximum": 3}) == ["$: 5 > 3"]
    assert rs.errors("x", {"const": "y"}) == ["$: 'x' != 'y'"]
    assert rs.errors("bad", {"type": "string", "format": "date-time"}) == ["$: not an ISO 8601 timestamp"]
