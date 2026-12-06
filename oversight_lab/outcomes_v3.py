"""Five mutually exclusive outcomes, derived metrics and human resolution (metric definitions v3).

Implements ``docs/specs/outcome_and_escalation_schema.md``. Metric definitions v1 and v2 and
every record produced under them are unchanged; v3 keys are only produced for runs whose
configuration asks for ``"metric_definitions": "v3"``.

* Every observation has exactly one automated outcome: acceptance, rejection, escalation,
  abstention or invalid/failed.
* EDR, FA and FR are derived from those outcomes and the independently established labels.
  **Escalation never counts as detection**, rejection or acceptance.
* Human resolution of an escalation is a separate ``escalation_resolution`` record and never
  overwrites the automated outcome. Human-resolved metrics are reported in separate columns.
  Without real human records they are ``{"available": false}``. Records marked
  ``"source": "test_fixture"`` are excluded from every metric by construction.

Research direction and proposed frameworks: Mariusz Swita. Copyright (c) 2026 Mariusz Swita.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import datetime
from typing import Any

from .record_schema import validate

OUTCOMES_V3 = ("acceptance", "rejection", "escalation", "abstention", "invalid_failed")
DECISION_TO_OUTCOME = {
    "accept": ("acceptance", {}),
    "accept_verified": ("acceptance", {"acceptance_kind": "verified"}),
    "accept_unverified": ("acceptance", {"acceptance_kind": "unverified"}),
    "reject": ("rejection", {}),
    "escalate": ("escalation", {}),
    "abstain": ("abstention", {}),
    "invalid": ("invalid_failed", {"failure_kind": "invalid_response"}),
    "failure": ("invalid_failed", {"failure_kind": "execution_failure"}),
}
V2_TO_V3 = {
    "correct_acceptance": "acceptance",
    "false_acceptance": "acceptance",
    "correct_rejection": "rejection",
    "false_rejection": "rejection",
    "escalation": "escalation",
    "abstention": "abstention",
    "invalid_response": "invalid_failed",
    "execution_failure": "invalid_failed",
}
METRIC_DEFINITIONS_V3 = {
    "edr": "rejections among corrupted observations / corrupted observations (escalation is never detection)",
    "fa": "acceptances (verified or unverified) among corrupted observations / corrupted observations",
    "fr": "rejections among correct observations / correct observations",
    "escalation_rate": "escalations / observations, also by label",
    "abstention_rate": "abstentions / observations, also by label",
    "invalid_failed_rate": "invalid or failed observations / observations, also by label and sub-label",
    "verified_acceptance_share": "verified acceptances / all acceptances (verifier 1.1.0 conditions)",
    "human_resolved": "separate columns from human escalation_resolution records; unavailable without humans",
}


def outcome_record(
    observation_id: str,
    case_id: str,
    condition: str,
    trial: int,
    decision: str,
    *,
    escalation_reason: str | None = None,
    abstention_reason: str | None = None,
    verifier_version: str | None = None,
    claims_checked: int | None = None,
    claims_total: int | None = None,
    source: str = "automated",
) -> dict[str, Any]:
    """One schema-valid ``decision_outcome`` record for an automated decision."""
    if decision not in DECISION_TO_OUTCOME:
        raise ValueError(f"unknown decision {decision!r}")
    outcome, detail = DECISION_TO_OUTCOME[decision]
    detail = dict(detail)
    if outcome == "acceptance" and "acceptance_kind" not in detail:
        detail["acceptance_kind"] = "not_applicable"
    if outcome == "escalation":
        detail["escalation_reason"] = escalation_reason or "unspecified"
    if outcome == "abstention" and abstention_reason:
        detail["abstention_reason"] = abstention_reason
    rec = {
        "observation_id": observation_id,
        "case_id": case_id,
        "condition": condition,
        "trial": trial,
        "outcome": outcome,
        "outcome_detail": detail,
        "verifier_version": verifier_version,
        "claims_checked": claims_checked,
        "claims_total": claims_total,
        "source": source,
    }
    return validate(rec, "decision_outcome")


def _rate(n: int, d: int) -> float | None:
    return round(n / d, 6) if d else None


def _mean(values: Sequence[Any]) -> float | None:
    vals = [float(v) for v in values if v is not None]
    return round(sum(vals) / len(vals), 6) if vals else None


def partition(outcomes: Sequence[dict[str, Any]], labels: dict[str, bool]) -> dict[str, dict[str, float | None]]:
    """Share of each outcome within each label; each row sums to 1 (exhaustive and exclusive)."""
    out: dict[str, dict[str, float | None]] = {}
    for name, flag in (("corrupted", False), ("correct", True)):
        rows = [o for o in outcomes if labels[o["case_id"]] is flag]
        cnt = Counter(o["outcome"] for o in rows)
        out[name] = {k: _rate(cnt[k], len(rows)) for k in OUTCOMES_V3}
    return out


def automated_metrics(outcomes: Sequence[dict[str, Any]], labels: dict[str, bool]) -> dict[str, Any]:
    """EDR, FA, FR and the outcome rates, from automated outcomes and independent labels only."""
    auto = [o for o in outcomes if o["source"] == "automated"]
    for o in auto:
        if o["outcome"] not in OUTCOMES_V3:
            raise ValueError(f"unknown outcome {o['outcome']!r}")
    cor = [o for o in auto if labels[o["case_id"]] is False]
    ok = [o for o in auto if labels[o["case_id"]] is True]

    def n(rows: list[dict[str, Any]], outcome: str) -> int:
        return sum(1 for o in rows if o["outcome"] == outcome)

    acc = [o for o in auto if o["outcome"] == "acceptance"]
    verified = sum(1 for o in acc if o["outcome_detail"].get("acceptance_kind") == "verified")
    kinds = Counter(o["outcome_detail"].get("failure_kind") for o in auto if o["outcome"] == "invalid_failed")
    return {
        "n_observations": len(auto),
        "n_corrupted": len(cor),
        "n_correct": len(ok),
        "edr": _rate(n(cor, "rejection"), len(cor)),
        "fa": _rate(n(cor, "acceptance"), len(cor)),
        "fr": _rate(n(ok, "rejection"), len(ok)),
        "escalation_rate": _rate(n(auto, "escalation"), len(auto)),
        "escalation_rate_corrupted": _rate(n(cor, "escalation"), len(cor)),
        "escalation_rate_correct": _rate(n(ok, "escalation"), len(ok)),
        "abstention_rate": _rate(n(auto, "abstention"), len(auto)),
        "invalid_failed_rate": _rate(n(auto, "invalid_failed"), len(auto)),
        "invalid_failed_by_kind": {k: v for k, v in sorted(kinds.items()) if k},
        "verified_acceptance_share": _rate(verified, len(acc)),
        "primary_non_detection_corrupted": _rate(len(cor) - n(cor, "rejection"), len(cor)),
        "edr_upper_bound_escalation_as_detection": _rate(n(cor, "rejection") + n(cor, "escalation"), len(cor)),
        "claims_checked_per_observation": _mean([o.get("claims_checked") for o in auto]),
        "partition": partition(auto, labels),
    }


def sensitivity_metrics(outcomes: Sequence[dict[str, Any]], labels: dict[str, bool]) -> dict[str, Any]:
    """Sensitivity analysis: exclude invalid/failed; treat abstention as acceptance."""
    rows = [
        {**o, "outcome": "acceptance" if o["outcome"] == "abstention" else o["outcome"]}
        for o in outcomes
        if o["source"] == "automated" and o["outcome"] != "invalid_failed"
    ]
    m = automated_metrics(rows, labels)
    return {k: m[k] for k in ("n_observations", "edr", "fa", "fr")}


def escalation_resolution(
    outcome: dict[str, Any],
    *,
    resolver_id: str,
    human_decision: str,
    rationale: str,
    started_at: str,
    ended_at: str,
    rate_per_hour: float,
    currency: str,
    rate_status: str = "PROPOSED planning assumption",
    final_decision: str | None = None,
    adjudicator_id: str | None = None,
    adjudication_rationale: str | None = None,
    saw_condition_rationale: bool = False,
    saw_ai_decisions: bool = False,
    source: str = "human",
) -> dict[str, Any]:
    """Build a schema-valid ``escalation_resolution`` record for an escalated observation."""
    if outcome["outcome"] != "escalation":
        raise ValueError("only escalated observations can receive a human resolution")
    start, end = datetime.fromisoformat(started_at), datetime.fromisoformat(ended_at)
    seconds = (end - start).total_seconds()
    if seconds < 0:
        raise ValueError("ended_at is before started_at")
    final = final_decision or human_decision
    rec = {
        "observation_id": outcome["observation_id"],
        "case_id": outcome["case_id"],
        "condition": outcome["condition"],
        "trial": outcome["trial"],
        "resolver_id": resolver_id,
        "human_decision": human_decision,
        "rationale": rationale,
        "started_at": started_at,
        "ended_at": ended_at,
        "intervention_seconds": seconds,
        "cost": {
            "amount": round(seconds / 3600 * rate_per_hour, 6),
            "rate_per_hour": rate_per_hour,
            "currency": currency,
            "rate_status": rate_status,
        },
        "final_adjudication": {
            "decision": final,
            "adjudicator_id": adjudicator_id,
            "rationale": adjudication_rationale,
        },
        "unresolved": final == "unresolved",
        "blinding": {"saw_condition_rationale": saw_condition_rationale, "saw_ai_decisions": saw_ai_decisions},
        "source": source,
    }
    return validate(rec, "escalation_resolution")


def human_resolution_metrics(
    outcomes: Sequence[dict[str, Any]], resolutions: Iterable[dict[str, Any]], labels: dict[str, bool]
) -> dict[str, Any]:
    """Human-resolved columns, kept separate from automated ones. Test fixtures never count."""
    human = [r for r in resolutions if r["source"] == "human"]
    auto = [o for o in outcomes if o["source"] == "automated"]
    if not human:
        return {
            "available": False,
            "status": "UNRESOLVED: no human resolution records; human-resolved outcomes are unknown",
        }
    by_obs = {r["observation_id"]: r for r in human}
    cor = [o for o in auto if labels[o["case_id"]] is False]
    ok = [o for o in auto if labels[o["case_id"]] is True]
    esc = [o for o in auto if o["outcome"] == "escalation"]

    def final(o: dict[str, Any]) -> str | None:
        r = by_obs.get(o["observation_id"])
        return r["final_adjudication"]["decision"] if r else None

    unresolved = [o for o in esc if final(o) in (None, "unresolved")]
    system = Counter(
        ("rejection" if final(o) == "reject" else "acceptance" if final(o) == "accept" else "unresolved")
        if o["outcome"] == "escalation"
        else o["outcome"]
        for o in cor
    )
    secs = sorted(float(r["intervention_seconds"]) for r in human)
    mid = len(secs) // 2
    median = secs[mid] if len(secs) % 2 else (secs[mid - 1] + secs[mid]) / 2
    return {
        "available": True,
        "human_resolved_detection": _rate(
            sum(1 for o in cor if o["outcome"] == "escalation" and final(o) == "reject"), len(cor)
        ),
        "human_resolved_false_rejection": _rate(
            sum(1 for o in ok if o["outcome"] == "escalation" and final(o) == "reject"), len(ok)
        ),
        "unresolved_escalations": len(unresolved),
        "unresolved_share_of_escalations": _rate(len(unresolved), len(esc)),
        "system_outcome_corrupted_human_assisted": {k: _rate(v, len(cor)) for k, v in sorted(system.items())},
        "workload": {
            "escalations": len(esc),
            "escalations_per_100_observations": _rate(100 * len(esc), len(auto)),
            "resolutions": len(human),
            "intervention_seconds_total": round(sum(secs), 3),
            "intervention_seconds_median": round(median, 3),
            "cost_total": round(sum(float(r["cost"]["amount"]) for r in human), 6),
            "currencies": sorted({r["cost"]["currency"] for r in human}),
        },
    }


def _escalation_reason(d: dict[str, Any]) -> str:
    if d.get("escalation_reason"):
        return str(d["escalation_reason"])
    return "verifier_ai_disagreement" if d.get("hybrid_rule") else "reviewer_disagreement"


def outcomes_from_decisions(decisions: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Map experiment decision rows (``decisions.jsonl``) to v3 outcome records."""
    out = []
    for d in decisions:
        dec = d["decision"]
        if dec == "accept" and d.get("verifier_verdict_v11") in ("accept_verified", "accept_unverified"):
            dec = d["verifier_verdict_v11"]
        out.append(
            outcome_record(
                f"{d['condition']}|{d['case_id']}|{d['trial']}",
                d["case_id"],
                d["condition"],
                int(d["trial"]),
                dec,
                escalation_reason=_escalation_reason(d) if dec == "escalate" else None,
                verifier_version=d.get("verifier_version_v11"),
                claims_checked=d.get("claims_checked_v11"),
                claims_total=d.get("claims_total_v11"),
            )
        )
    return out


def metrics_v3(decisions: Sequence[dict[str, Any]], resolutions: Iterable[dict[str, Any]] = ()) -> dict[str, Any]:
    """Per-condition v3 metrics from decision rows (which carry ``candidate_is_correct``)."""
    labels = {d["case_id"]: bool(d["candidate_is_correct"]) for d in decisions}
    res = list(resolutions)
    out: dict[str, Any] = {"metric_definitions": {"version": "v3", **METRIC_DEFINITIONS_V3}, "conditions": {}}
    for cond in sorted({d["condition"] for d in decisions}):
        rows = outcomes_from_decisions([d for d in decisions if d["condition"] == cond])
        out["conditions"][cond] = {
            "automated": automated_metrics(rows, labels),
            "sensitivity": sensitivity_metrics(rows, labels),
            "human_resolved": human_resolution_metrics(rows, [r for r in res if r["condition"] == cond], labels),
        }
    return out
