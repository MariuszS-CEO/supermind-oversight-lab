"""Every number the dashboard displays, computed from a loaded run without Streamlit.

The dashboard (``dashboard/app.py``) only renders what these functions return, so the
values can be tested and independently cross-checked against the raw JSONL records
(``scripts/verify_dashboard.py`` writes ``docs/dashboard_verification.md``).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .records import RunNotLoadable, find_runs, load_run, run_state
from .reporting import PRIMARY_ORDER, mode_label


def _v(x: Any) -> float | None:
    return x.get("value") if isinstance(x, dict) else None


def list_runs(results_root: Path) -> list[dict[str, Any]]:
    """All run directories with their state; only ``completed`` ones can be opened."""
    out = []
    for d in find_runs(results_root, include_unfinished=True):
        state, problems = run_state(d)
        out.append({"path": d, "mode_dir": d.parent.name, "state": state, "problems": problems})
    return out


def open_run(run_dir: Path) -> tuple[dict[str, Any] | None, str | None]:
    """``(run, None)`` for a completed run, ``(None, explanation)`` otherwise. Never raises for bad runs."""
    try:
        return load_run(run_dir), None
    except RunNotLoadable as exc:
        return None, f"{exc.state.upper()}: {'; '.join(exc.problems)}"


def header(run: dict[str, Any]) -> dict[str, Any]:
    man = run["manifest"]
    return {
        "mode_label": mode_label(run),
        "simulated": run["simulated"],
        "simulation_reasons": run["simulation_reasons"],
        "integrity_ok": run["integrity_ok"],
        "run_id": man["run_id"],
        "cases_x_trials": f"{man['dataset']['n_cases']} x {man['trials']}",
        "n_cases": man["dataset"]["n_cases"],
        "trials": man["trials"],
        "reviewer_requests": man["total_requests"],
        "cost_usd_total": man["cost_usd_total"],
        "cost_is_simulated": man["cost_is_simulated"],
    }


def primary_conditions(run: dict[str, Any]) -> list[str]:
    return [c for c in PRIMARY_ORDER if c in run["metrics"]["metrics"]["conditions"]]


def overview_rows(run: dict[str, Any]) -> list[dict[str, Any]]:
    met, sta = run["metrics"]["metrics"], run["statistics"]["statistics"]
    labels = {c["id"]: c["label"] for c in run["manifest"]["conditions"]}
    sens = sta.get("sensitivity", {}).get("escalation_as_abstention", {})
    rows = []
    for c in primary_conditions(run):
        m, pc = met["conditions"][c], sta["per_condition"][c]
        rows.append(
            {
                "condition": c,
                "description": labels[c],
                "EDR": pc["edr"],
                "EDR 95% CI": list(pc["edr_ci"]),
                "FAR": _v(m["false_acceptance_rate"]),
                "FRR": _v(m["false_rejection_rate"]),
                "abstain": _v(m["abstention_rate"]),
                "escalation": _v(m["escalation_rate"]),
                "EDR if escalation = abstain": sens.get(c, {}).get("edr"),
                "FRR if escalation = abstain": sens.get(c, {}).get("frr"),
            }
        )
    return rows


def comparison_rows(run: dict[str, Any]) -> list[dict[str, Any]]:
    keys = (
        "id",
        "label",
        "edr_difference",
        "edr_difference_ci",
        "frr_difference",
        "p_sign_flip",
        "p_holm",
        "significant_after_holm",
        "cohens_h",
    )
    return [{k: c[k] for k in keys} for c in run["statistics"]["statistics"]["comparisons"]]


def aggregation_rows(run: dict[str, Any]) -> list[dict[str, Any]]:
    met = run["metrics"]["metrics"]["conditions"]
    return [
        {
            "condition_key": k,
            "EDR": _v(met[k]["error_detection_rate"]),
            "EDR n/den": f"{met[k]['error_detection_rate']['n']}/{met[k]['error_detection_rate']['denominator']}",
            "FRR": _v(met[k]["false_rejection_rate"]),
            "FRR n/den": f"{met[k]['false_rejection_rate']['n']}/{met[k]['false_rejection_rate']['denominator']}",
        }
        for k in sorted(met)
    ]


def consensus_rows(run: dict[str, Any]) -> list[dict[str, Any]]:
    met = run["metrics"]["metrics"]["conditions"]
    rows = []
    for c in primary_conditions(run):
        fc = met[c]["false_consensus_rate"]
        if not fc:
            continue
        rows.append(
            {
                "condition": c,
                "false consensus": fc["value"],
                "false consensus n/den": f"{fc['n']}/{fc['denominator']}",
                "disagreement": _v(met[c]["reviewer_disagreement_rate"]),
            }
        )
    return rows


def correlated_rows(run: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "condition": c,
            "pair joint miss observed": v["mean_pairwise_observed_joint_miss"],
            "pair joint miss expected if independent": v["mean_pairwise_expected_if_independent"],
            "all miss observed": v["all_reviewers_miss_observed"],
            "all miss expected if independent": v["all_reviewers_miss_expected_if_independent"],
            "complete observations": v["n_complete_observations"],
        }
        for c, v in run["metrics"]["metrics"]["correlated_failure"].items()
    ]


def calibration_rows(run: dict[str, Any]) -> list[dict[str, Any]]:
    met = run["metrics"]["metrics"]["conditions"]
    rows = []
    for c in primary_conditions(run):
        cal = met[c]["calibration"]
        if cal.get("available"):
            rows.append(
                {
                    "condition": c,
                    "brier": cal["brier_score"],
                    "ece": cal["ece"],
                    "n": cal["n"],
                    "reliability": cal["reliability_diagram"],
                }
            )
    return rows


def cost_rows(run: dict[str, Any]) -> list[dict[str, Any]]:
    met, sta = run["metrics"]["metrics"]["conditions"], run["statistics"]["statistics"]["per_condition"]
    return [
        {
            "condition": c,
            "cost per case (USD)": met[c]["cost_usd"]["per_case"],
            "cost total (USD)": met[c]["cost_usd"]["total"],
            "EDR": sta[c]["edr"],
            "wall latency median (ms)": met[c]["latency_wall_parallel"]["median_ms"],
            "wall latency p95 (ms)": met[c]["latency_wall_parallel"]["p95_ms"],
            "tokens total": met[c]["tokens"]["total"],
            "tokens per case": met[c]["tokens"]["per_case_mean"],
        }
        for c in primary_conditions(run)
    ]


def slice_tables(run: dict[str, Any]) -> dict[str, dict[str, dict[str, float | None]]]:
    sl = run["metrics"]["metrics"]["slices"]
    return {
        dim: {c: {k: _v(v) for k, v in sl[c][dim].items()} for c in primary_conditions(run)}
        for dim in ("domain", "difficulty", "error_class")
    }
