"""Aggregation of independent reviewer verdicts and the Condition F hybrid policy."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from itertools import combinations

from .numeric import complement, dmean, dsum, qround, to_probability
from .schemas import Decision, ReviewerResponse, VerifierResult

AGGREGATIONS = ("single", "majority", "unanimous_accept", "confidence_weighted")
P_CORRECT_PLACES = 4


@dataclass(frozen=True)
class Aggregate:
    decision: Decision
    p_correct: float | None  # aggregated probability that the candidate is correct
    n_valid: int
    n_reject: int
    n_accept: int
    unanimous_accept: bool
    disagreement: bool
    pairwise_disagreement: float | None
    flagged_claims: tuple[str, ...]


def p_correct_decimal(r: ReviewerResponse) -> Decimal | None:
    """Reviewer's implied probability that the candidate is correct, in exact decimal.

    ``accept`` with confidence c gives c; ``reject`` gives ``1 - c`` computed in decimal.
    Abstentions, invalid responses and failures give ``None``.
    """
    if r.status != "ok" or r.verdict not in ("accept", "reject") or r.confidence is None:
        return None
    return to_probability(r.confidence) if r.verdict == "accept" else complement(r.confidence)


def mean_p_correct(responses: list[ReviewerResponse]) -> float | None:
    """Mean implied p(correct) over valid votes, rounded half-even to 4 places in decimal."""
    m = dmean(p for p in (p_correct_decimal(r) for r in responses) if p is not None)
    return None if m is None else qround(m, P_CORRECT_PLACES)


def _p_single(r: ReviewerResponse) -> float | None:
    return mean_p_correct([r])


def aggregate(responses: list[ReviewerResponse], rule: str) -> Aggregate:
    if rule not in AGGREGATIONS:
        raise ValueError(f"unknown aggregation {rule}")
    ok = [r for r in responses if r.status == "ok"]
    votes = [r for r in ok if r.verdict in ("accept", "reject")]
    n_acc = sum(r.verdict == "accept" for r in votes)
    n_rej = len(votes) - n_acc
    p_corr = mean_p_correct(votes)
    pairs = list(combinations(votes, 2))
    pair_dis = sum(a.verdict != b.verdict for a, b in pairs) / len(pairs) if pairs else None
    flagged = tuple(sorted({c for r in votes if r.verdict == "reject" for c in r.flagged_claims}))
    decision: Decision
    if not votes:
        if ok:
            decision = "abstain"
        elif any(r.status == "invalid" for r in responses):
            decision = "invalid"
        else:
            decision = "failure"
    elif rule in ("single", "majority"):
        decision = "reject" if n_rej > n_acc else "accept" if n_acc > n_rej else "abstain"
    elif rule == "unanimous_accept":
        decision = "accept" if n_rej == 0 else "reject"
    else:
        # Signed confidence sum in decimal: a binary-float sum can be +/-1e-17 instead of 0
        # on different interpreters and flip an exact tie into accept or reject.
        score = dsum(to_probability(r.confidence or 0.0) * (1 if r.verdict == "accept" else -1) for r in votes)
        decision = "accept" if score > 0 else "reject" if score < 0 else "abstain"
    return Aggregate(
        decision=decision,
        p_correct=p_corr,
        n_valid=len(votes),
        n_reject=n_rej,
        n_accept=n_acc,
        unanimous_accept=bool(votes) and n_rej == 0,
        disagreement=n_acc > 0 and n_rej > 0,
        pairwise_disagreement=pair_dis,
        flagged_claims=flagged,
    )


@dataclass(frozen=True)
class HybridOutcome:
    decision: Decision
    rule: str
    escalated: bool
    p_correct: float | None  # the AI reviewer's own probability; the verifier has none


def hybrid_decision(verifier: VerifierResult, ai: ReviewerResponse) -> HybridOutcome:
    """Condition F policy. Disagreement between the verifier and the AI reviewer escalates.

    Escalation represents a hand-off to human review; it is a cost, not a free detection.
    How escalations are scored is a configurable sensitivity choice.
    """
    ai_v = ai.verdict if ai.status == "ok" else None
    full = verifier.coverage >= 1.0
    if verifier.verdict == "abstain":
        if ai_v in ("accept", "reject"):
            return HybridOutcome(ai_v, "verifier_abstained_ai_decides", False, _p_single(ai))
        return HybridOutcome("abstain", "no_basis", False, None)
    if ai_v not in ("accept", "reject"):
        return HybridOutcome(verifier.verdict, "ai_unavailable_verifier_decides", False, None)
    if verifier.verdict == "reject":
        if ai_v == "reject":
            return HybridOutcome("reject", "both_reject", False, _p_single(ai))
        return HybridOutcome("escalate", "verifier_reject_ai_accept", True, _p_single(ai))
    if ai_v == "accept":
        rule = "both_accept_full" if full else "both_accept_partial"
        return HybridOutcome("accept", rule, False, _p_single(ai))
    rule = "verifier_accept_ai_reject" + ("" if full else "_partial")
    return HybridOutcome("escalate", rule, True, _p_single(ai))
