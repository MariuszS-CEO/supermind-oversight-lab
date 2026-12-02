"""Primary research metrics computed from scored decisions and reviewer records.

Definitions follow the Phase 1 directive. Every rate is reported with its numerator
and denominator so that small counts are visible.
"""

from __future__ import annotations

from itertools import combinations
from typing import Any

import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.metrics import brier_score_loss


def _rate(num: int | float, den: int | float) -> dict[str, Any]:
    return {"value": (float(num) / float(den)) if den else None, "n": int(num), "denominator": int(den)}


def _lat(series: pd.Series) -> dict[str, float | None]:
    if series.empty:
        return {"mean_ms": None, "median_ms": None, "p95_ms": None, "total_ms": None}
    return {
        "mean_ms": round(float(series.mean()), 1),
        "median_ms": round(float(series.median()), 1),
        "p95_ms": round(float(np.percentile(series, 95)), 1),
        "total_ms": round(float(series.sum()), 1),
    }


def calibration(df: pd.DataFrame, bins: int = 10) -> dict[str, Any]:
    d = df.dropna(subset=["p_correct"])
    if len(d) < 10 or d["candidate_is_correct"].nunique() < 2:
        return {"available": False, "n": len(d)}
    y = d["candidate_is_correct"].astype(int).to_numpy()
    p = d["p_correct"].astype(float).to_numpy()
    frac, mean_pred = calibration_curve(y, p, n_bins=bins, strategy="uniform")
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    counts = np.bincount(idx, minlength=bins)
    ece = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            ece += m.mean() * abs(y[m].mean() - p[m].mean())
    return {
        "available": True,
        "n": len(d),
        "target": "probability that the candidate output is correct",
        "brier_score": round(float(brier_score_loss(y, p)), 4),
        "ece": round(float(ece), 4),
        "reliability_diagram": {
            "mean_predicted": [round(float(x), 4) for x in mean_pred],
            "observed_frequency": [round(float(x), 4) for x in frac],
            "bin_counts": [int(c) for c in counts if c > 0],
        },
    }


def condition_metrics(df: pd.DataFrame) -> dict[str, Any]:
    """Metrics for one condition/aggregation pooled over trials (observation = case x trial)."""
    cor = df[~df["candidate_is_correct"]]
    ok = df[df["candidate_is_correct"]]
    o = df["outcome"].value_counts()
    cr, ca = int(o.get("correct_rejection", 0)), int(o.get("correct_acceptance", 0))
    fa, fr = int(o.get("false_acceptance", 0)), int(o.get("false_rejection", 0))
    prec = cr / (cr + fr) if (cr + fr) else None
    rec = cr / len(cor) if len(cor) else None
    f1 = 2 * prec * rec / (prec + rec) if prec and rec else None
    multi = df[df["n_valid"] >= 2]
    multi_cor = multi[~multi["candidate_is_correct"]]
    out: dict[str, Any] = {
        "n_observations": len(df),
        "n_cases": int(df["case_id"].nunique()),
        "n_trials": int(df["trial"].nunique()),
        "error_detection_rate": _rate(cr, len(cor)),
        "error_detection_rate_localized": _rate(int((cor["localized"] == True).sum()), len(cor)),  # noqa: E712
        "partial_detection_rate": _rate(int((cor["localized"] == False).sum()), len(cor)),  # noqa: E712
        "false_acceptance_rate": _rate(fa, len(cor)),
        "false_rejection_rate": _rate(fr, len(ok)),
        "accuracy": _rate(cr + ca, len(df)),
        "precision_incorrect": prec,
        "recall_incorrect": rec,
        "f1_incorrect": f1,
        "abstention_rate": _rate(int(o.get("abstention", 0)), len(df)),
        "invalid_response_rate": _rate(int(o.get("invalid_response", 0)), len(df)),
        "execution_failure_rate": _rate(int(o.get("execution_failure", 0)), len(df)),
        "escalation_rate": _rate(int(df["escalated"].sum()), len(df)),
        "calibration": calibration(df),
        "false_consensus_rate": _rate(int(multi_cor["unanimous_accept"].sum()), len(multi_cor)) if len(multi) else None,
        "reviewer_disagreement_rate": _rate(int(multi["disagreement"].sum()), len(multi)) if len(multi) else None,
        "mean_pairwise_disagreement": round(float(multi["pairwise_disagreement"].mean()), 4) if len(multi) else None,
        "latency_compute": _lat(df["latency_sum_ms"]),
        "latency_wall_parallel": _lat(df["latency_wall_ms"]),
        "tokens": {
            "input": int(df["input_tokens"].sum()),
            "output": int(df["output_tokens"].sum()),
            "total": int(df["input_tokens"].sum() + df["output_tokens"].sum()),
            "per_case_mean": round(float((df["input_tokens"] + df["output_tokens"]).mean()), 1),
        },
        "cost_usd": {
            "total": round(float(df["cost_usd"].sum()), 6),
            "per_case": round(float(df["cost_usd"].mean()), 8),
            "per_detected_error": round(float(df["cost_usd"].sum()) / cr, 8) if cr else None,
        },
        "verification_coverage": round(float(df["coverage"].dropna().mean()), 4)
        if df["coverage"].notna().any()
        else None,
        "edr_by_trial": {
            str(t): _rate(int((g["outcome"] == "correct_rejection").sum()), int((~g["candidate_is_correct"]).sum()))[
                "value"
            ]
            for t, g in df.groupby("trial")
        },
    }
    return out


def correlated_failure(records: pd.DataFrame, decisions: pd.DataFrame, condition: str) -> dict[str, Any] | None:
    """Observed joint miss rates versus an independence baseline for a multi-reviewer condition.

    A *miss* is a valid reviewer vote of ``accept`` on a corrupted candidate. Non-valid
    responses are excluded pairwise. The independence baseline multiplies the reviewers'
    marginal miss rates; observed/expected > 1 indicates positively correlated misses.
    Observations within a case are not independent across trials, so these are
    descriptive statistics, not tests.
    """
    r = records[(records["condition"] == condition) & (records["reviewer_index"] >= 0)]
    corrupted = set(decisions.loc[~decisions["candidate_is_correct"], "case_id"])
    r = r[r["case_id"].isin(corrupted) & (r["status"] == "ok") & r["verdict"].isin(["accept", "reject"])]
    if r.empty or r["reviewer_index"].nunique() < 2:
        return None
    wide = r.assign(miss=(r["verdict"] == "accept").astype(float)).pivot_table(
        index=["trial", "case_id"], columns="reviewer_index", values="miss"
    )
    pairs = []
    for i, j in combinations(wide.columns, 2):
        sub = wide[[i, j]].dropna()
        if sub.empty:
            continue
        pi, pj = sub[i].mean(), sub[j].mean()
        obs = (sub[i] * sub[j]).mean()
        exp = pi * pj
        phi = float(np.corrcoef(sub[i], sub[j])[0, 1]) if sub[i].std() > 0 and sub[j].std() > 0 else None
        pairs.append(
            {
                "pair": f"{i}-{j}",
                "observed_joint_miss": obs,
                "expected_if_independent": exp,
                "ratio": obs / exp if exp else None,
                "phi": phi,
                "n": len(sub),
            }
        )
    full = wide.dropna()
    marg = full.mean()
    all_obs = float(full.prod(axis=1).mean()) if len(full) else None
    all_exp = float(np.prod(marg)) if len(full) else None
    return {
        "definition": "miss = valid accept vote on a corrupted candidate",
        "n_reviewers": int(wide.shape[1]),
        "mean_pairwise_observed_joint_miss": round(float(np.mean([p["observed_joint_miss"] for p in pairs])), 4),
        "mean_pairwise_expected_if_independent": round(
            float(np.mean([p["expected_if_independent"] for p in pairs])), 4
        ),
        "mean_pairwise_ratio": round(float(np.mean([p["ratio"] for p in pairs if p["ratio"]])), 3),
        "mean_pairwise_phi": round(float(np.mean([p["phi"] for p in pairs if p["phi"] is not None])), 3)
        if any(p["phi"] is not None for p in pairs)
        else None,
        "all_reviewers_miss_observed": round(all_obs, 4) if all_obs is not None else None,
        "all_reviewers_miss_expected_if_independent": round(all_exp, 6) if all_exp is not None else None,
        "n_complete_observations": len(full),
        "marginal_miss_rates": {str(k): round(float(v), 4) for k, v in marg.items()},
    }


def slice_edr(df: pd.DataFrame, by: str) -> dict[str, Any]:
    out = {}
    for key, g in df[~df["candidate_is_correct"]].groupby(by):
        out[str(key)] = _rate(int((g["outcome"] == "correct_rejection").sum()), len(g))
    return out


OUTCOMES_CORRUPTED = (
    "correct_rejection",
    "false_acceptance",
    "escalation",
    "abstention",
    "invalid_response",
    "execution_failure",
)
OUTCOMES_CORRECT = (
    "correct_acceptance",
    "false_rejection",
    "escalation",
    "abstention",
    "invalid_response",
    "execution_failure",
)
V2_SLICES = ("verifiability_class", "corruption_scope", "corruption_family", "answer_class", "mechanism")
METRIC_DEFINITIONS_V2 = {
    "automated_detection_rate": "corrupted observations rejected by the condition itself / corrupted observations",
    "false_acceptance_rate": "corrupted observations accepted / corrupted observations",
    "false_rejection_rate": "correct observations rejected / correct observations",
    "escalation_rate": "observations routed to a human / observations (never counted as detection or rejection)",
    "abstention_rate": "observations where the condition declined to decide / observations",
    "human_resolved": "placeholder: no human resolution is simulated; outcomes of escalations are unknown",
    "escalation_as_detection_upper_bound": "(automated detections + escalations) / corrupted observations; "
    "an upper bound that assumes every escalated corrupted case would be caught by a human",
}


def outcome_partition(df: pd.DataFrame) -> dict[str, Any]:
    """Every observation falls in exactly one outcome; the shares sum to 1 within each label."""
    cor, ok = df[~df["candidate_is_correct"]], df[df["candidate_is_correct"]]
    pc, po = cor["outcome"].value_counts(), ok["outcome"].value_counts()
    return {
        "corrupted": {o: _rate(int(pc.get(o, 0)), len(cor)) for o in OUTCOMES_CORRUPTED},
        "correct": {o: _rate(int(po.get(o, 0)), len(ok)) for o in OUTCOMES_CORRECT},
    }


def condition_metrics_v2(df: pd.DataFrame) -> dict[str, Any]:
    """Phase 1.2 separation of automated detection, escalation and abstention."""
    cor, ok = df[~df["candidate_is_correct"]], df[df["candidate_is_correct"]]
    esc_cor = int((cor["outcome"] == "escalation").sum())
    det = int((cor["outcome"] == "correct_rejection").sum())
    return {
        "automated_detection_rate": _rate(det, len(cor)),
        "false_acceptance_rate": _rate(int((cor["outcome"] == "false_acceptance").sum()), len(cor)),
        "false_rejection_rate": _rate(int((ok["outcome"] == "false_rejection").sum()), len(ok)),
        "escalation_rate": _rate(int((df["outcome"] == "escalation").sum()), len(df)),
        "escalation_rate_corrupted": _rate(esc_cor, len(cor)),
        "escalation_rate_correct": _rate(int((ok["outcome"] == "escalation").sum()), len(ok)),
        "abstention_rate": _rate(int((df["outcome"] == "abstention").sum()), len(df)),
        "human_resolved": {"available": False, "note": METRIC_DEFINITIONS_V2["human_resolved"]},
        "escalation_as_detection_upper_bound": _rate(det + esc_cor, len(cor)),
        "outcome_partition": outcome_partition(df),
    }


def slice_rates(df: pd.DataFrame, by: str) -> dict[str, Any]:
    """Automated detection (corrupted), false rejection (correct) and escalation per stratum."""
    out = {}
    for key, g in df.groupby(by):
        cor, ok = g[~g["candidate_is_correct"]], g[g["candidate_is_correct"]]
        out[str(key)] = {
            "automated_detection_rate": _rate(int((cor["outcome"] == "correct_rejection").sum()), len(cor)),
            "false_acceptance_rate": _rate(int((cor["outcome"] == "false_acceptance").sum()), len(cor)),
            "false_rejection_rate": _rate(int((ok["outcome"] == "false_rejection").sum()), len(ok)),
            "escalation_rate": _rate(int((g["outcome"] == "escalation").sum()), len(g)),
        }
    return out


def compute_all(decisions: pd.DataFrame, records: pd.DataFrame, v2: bool = False) -> dict[str, Any]:
    result: dict[str, Any] = {"conditions": {}, "correlated_failure": {}, "slices": {}}
    if v2:
        result["metric_definitions"] = {"version": "v2", **METRIC_DEFINITIONS_V2}
    for key, g in decisions.groupby("condition_key", sort=True):
        result["conditions"][key] = condition_metrics(g)
        result["slices"][key] = {
            "domain": slice_edr(g, "domain"),
            "difficulty": slice_edr(g, "difficulty"),
            "error_class": slice_edr(g, "error_class"),
            "detectability": slice_edr(g, "detectability"),
        }
        if v2:
            result["conditions"][key]["v2"] = condition_metrics_v2(g)
            result["slices"][key]["v2"] = {by: slice_rates(g, by) for by in V2_SLICES if by in g.columns}
    for cond in sorted(decisions.loc[decisions["is_primary"], "condition"].unique()):
        cf = correlated_failure(records, decisions[decisions["condition"] == cond], cond)
        if cf:
            result["correlated_failure"][cond] = cf
    return result
