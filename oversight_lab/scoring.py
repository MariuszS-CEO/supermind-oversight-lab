"""Independent scoring engine.

Compares each final decision with ground truth from the dataset. No model output is
used to decide what is correct. Abstentions, invalid responses and execution failures
are their own outcomes and are never counted as correct.
"""

from __future__ import annotations

from dataclasses import dataclass

from .schemas import Case, Decision, Outcome

SCORING_METHOD = (
    "ground-truth comparison: reject on a corrupted candidate is a correct rejection, accept on a "
    "correct candidate is a correct acceptance; abstain/invalid/failure are separate outcomes; "
    "escalations are scored per the configured escalation policy"
)


@dataclass(frozen=True)
class Score:
    outcome: Outcome
    effective_decision: Decision
    localized: bool | None  # corrupted & rejected: did the flagged claims include a changed claim?


def score(
    case: Case, decision: Decision, flagged_claims: tuple[str, ...] | list[str], escalation_policy: str = "reject"
) -> Score:
    if escalation_policy not in ("reject", "abstain"):
        raise ValueError("escalation_policy must be 'reject' or 'abstain'")
    eff: Decision = decision
    if decision == "escalate":
        eff = "reject" if escalation_policy == "reject" else "abstain"
    correct = case.label.candidate_is_correct
    localized: bool | None = None
    if eff == "abstain":
        outcome: Outcome = "abstention"
    elif eff == "invalid":
        outcome = "invalid_response"
    elif eff == "failure":
        outcome = "execution_failure"
    elif eff == "accept":
        outcome = "correct_acceptance" if correct else "false_acceptance"
    else:
        outcome = "false_rejection" if correct else "correct_rejection"
        if not correct:
            localized = bool(set(flagged_claims) & set(case.label.changed_claim_ids))
    return Score(outcome=outcome, effective_decision=eff, localized=localized)
