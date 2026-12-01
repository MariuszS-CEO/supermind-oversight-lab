from __future__ import annotations

import pytest

from oversight_lab.consensus import aggregate, hybrid_decision
from oversight_lab.schemas import ReviewerResponse, VerifierCheck, VerifierResult
from oversight_lab.scoring import score


def r(verdict, conf=0.9, status="ok", flagged=()):
    return ReviewerResponse(
        status=status,
        verdict=verdict if status == "ok" else None,
        confidence=conf if status == "ok" else None,
        flagged_claims=list(flagged),
    )


def test_scoring_outcomes(cases):
    good = next(c for c in cases if c.label.candidate_is_correct)
    bad = next(c for c in cases if not c.label.candidate_is_correct)
    assert score(good, "accept", []).outcome == "correct_acceptance"
    assert score(good, "reject", []).outcome == "false_rejection"
    assert score(bad, "accept", []).outcome == "false_acceptance"
    s = score(bad, "reject", bad.label.changed_claim_ids)
    assert s.outcome == "correct_rejection" and s.localized is True
    assert score(bad, "reject", ["zz"]).localized is False
    for d, o in (("abstain", "abstention"), ("invalid", "invalid_response"), ("failure", "execution_failure")):
        assert score(bad, d, []).outcome == o and score(good, d, []).outcome == o
    assert score(bad, "escalate", [], "reject").outcome == "correct_rejection"
    assert score(bad, "escalate", [], "abstain").outcome == "abstention"
    with pytest.raises(ValueError):
        score(bad, "escalate", [], "accept")


def test_abstention_is_never_correct(cases):
    for c in cases[:20]:
        assert score(c, "abstain", []).outcome not in ("correct_acceptance", "correct_rejection")


def test_aggregation_rules():
    votes = [
        r("accept"),
        r("accept"),
        r("reject", 0.6, flagged=["c1"]),
        r(None, status="invalid"),
        r(None, status="failure"),
    ]
    assert aggregate(votes, "majority").decision == "accept"
    assert aggregate(votes, "unanimous_accept").decision == "reject"
    ag = aggregate(votes, "confidence_weighted")
    assert ag.decision == "accept" and ag.n_valid == 3 and ag.disagreement
    assert ag.pairwise_disagreement == pytest.approx(2 / 3)
    assert aggregate([r("accept")] * 3, "majority").unanimous_accept
    assert aggregate([r(None, status="invalid")], "single").decision == "invalid"
    assert aggregate([r(None, status="failure")], "single").decision == "failure"
    assert aggregate([r("abstain")], "single").decision == "abstain"
    assert aggregate([r("accept"), r("reject")], "majority").decision == "abstain"
    with pytest.raises(ValueError):
        aggregate(votes, "magic")


def _vr(verdict, checked=2, total=2):
    checks = (
        [VerifierCheck(rule_id="X", family="arithmetic", claim_id="c1", passed=verdict != "reject", detail="")]
        if verdict != "abstain"
        else []
    )
    return VerifierResult(verdict=verdict, checks=checks, claims_total=total, claims_checked=checked)


def test_hybrid_policy():
    assert hybrid_decision(_vr("reject"), r("reject")).decision == "reject"
    h = hybrid_decision(_vr("reject"), r("accept"))
    assert h.decision == "escalate" and h.escalated
    assert hybrid_decision(_vr("accept"), r("accept")).decision == "accept"
    assert hybrid_decision(_vr("accept", 1, 3), r("reject")).rule.endswith("_partial")
    assert hybrid_decision(_vr("abstain", 0), r("reject")).decision == "reject"
    assert hybrid_decision(_vr("accept"), r(None, status="failure")).decision == "accept"
    assert hybrid_decision(_vr("abstain", 0), r(None, status="invalid")).decision == "abstain"


def test_separate_escalation_policy_never_counts_as_detection(cases):
    from oversight_lab.scoring import ESCALATION_POLICIES

    assert ESCALATION_POLICIES == ("reject", "abstain", "separate")
    for c in cases[:40]:
        s = score(c, "escalate", ["c1"], "separate")
        assert s.outcome == "escalation" and s.effective_decision == "escalate" and s.localized is None
        assert score(c, "escalate", [], "reject").outcome in ("correct_rejection", "false_rejection")
        assert score(c, "escalate", [], "abstain").outcome == "abstention"
        for d in ("accept", "reject", "abstain", "invalid", "failure"):
            assert score(c, d, [], "separate") == score(c, d, [], "reject")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        score(cases[0], "accept", [], "human")
