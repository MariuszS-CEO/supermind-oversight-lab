"""Every number the dashboard displays, computed from a loaded run without Streamlit.

The dashboard (``dashboard/app.py``) only renders what these functions return, so the
values can be tested and independently cross-checked against the raw JSONL records
(``scripts/verify_dashboard.py`` writes ``docs/dashboard_verification.md``).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .records import RunNotLoadable, find_runs, load_run, run_state
from .reporting import PRIMARY_ORDER, is_v2, mode_label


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
    if is_v2(run):
        # Under metric definitions v2 escalations are never counted as detection or rejection, so
        # scoring them as abstentions changes nothing: the pooled rates are shown.
        sens = {
            c: {
                k: None if v is None else round(v, 4)
                for k, v in (
                    ("edr", _v(met["conditions"][c]["error_detection_rate"])),
                    ("frr", _v(met["conditions"][c]["false_rejection_rate"])),
                )
            }
            for c in primary_conditions(run)
        }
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


def metric_definitions(run: dict[str, Any]) -> str:
    return "v2" if is_v2(run) else "v1"


def experiment_caption(run: dict[str, Any]) -> str:
    man = run["manifest"]
    title = man.get("config", {}).get("title", "")
    return f"{man['experiment_id']}: {title}" if title else str(man["experiment_id"])


def definitions_note(run: dict[str, Any]) -> str:
    if is_v2(run):
        return (
            "Metric definitions v2: EDR is automated detection only. Escalations to a human are a separate "
            "outcome and are never counted as detection; human resolution is not simulated."
        )
    return (
        "Metric definitions v1 (Phase 1 / 1.1, historical): Condition F escalations were scored as rejections "
        "and therefore counted in EDR. Under the Phase 1.2 definitions escalation is a separate outcome; this "
        "run is displayed unchanged under the definitions it was recorded with."
    )


def overview_rows_v2(run: dict[str, Any]) -> list[dict[str, Any]]:
    """Automated detection, false acceptance/rejection, escalation and abstention, kept apart (v2 runs only)."""
    if not is_v2(run):
        return []
    met = run["metrics"]["metrics"]["conditions"]
    rows = []
    for c in primary_conditions(run):
        v = met[c]["v2"]
        rows.append(
            {
                "condition": c,
                "automated detection": _v(v["automated_detection_rate"]),
                "false acceptance": _v(v["false_acceptance_rate"]),
                "false rejection": _v(v["false_rejection_rate"]),
                "escalation (corrupted)": _v(v["escalation_rate_corrupted"]),
                "escalation (correct)": _v(v["escalation_rate_correct"]),
                "abstention": _v(v["abstention_rate"]),
                "human-resolved": "not simulated",
                "upper bound if escalations caught": _v(v["escalation_as_detection_upper_bound"]),
            }
        )
    return rows


def stratified_rows(run: dict[str, Any], by: str) -> list[dict[str, Any]]:
    """Exploratory within-stratum paired comparisons (v2 runs with ``stratify_by``)."""
    strat = run["statistics"]["statistics"].get("stratified", {}).get(by)
    if not strat:
        return []
    return [
        {
            "stratum": stratum,
            "comparison": r["id"],
            "EDR a": r["edr_a"],
            "EDR b": r["edr_b"],
            "difference": r["edr_difference"],
            "95% CI": r["edr_difference_ci"],
            "corrupted cases": r["n_corrupted_cases"],
            "p (unadjusted, exploratory)": r["p_sign_flip_unadjusted"],
        }
        for stratum, rows in strat["strata"].items()
        for r in rows
    ]


def is_v3(run: dict[str, Any]) -> bool:
    return "v3" in run["metrics"]["metrics"]


def overview_rows_v3(run: dict[str, Any]) -> list[dict[str, Any]]:
    """Five-outcome metrics (metric definitions v3; only runs that recorded them)."""
    if not is_v3(run):
        return []
    v3 = run["metrics"]["metrics"]["v3"]["outcomes"]["conditions"]
    rows = []
    for c in primary_conditions(run):
        if c not in v3:
            continue
        a = v3[c]["automated"]
        rows.append(
            {
                "condition": c,
                "EDR (v3)": a["edr"],
                "FA (v3)": a["fa"],
                "FR (v3)": a["fr"],
                "escalation rate": a["escalation_rate"],
                "abstention rate": a["abstention_rate"],
                "invalid/failed rate": a["invalid_failed_rate"],
                "human-resolved": "available"
                if v3[c]["human_resolved"]["available"]
                else "unavailable (no human records)",
            }
        )
    return rows


def correlated_rows_v3(run: dict[str, Any]) -> list[dict[str, Any]]:
    """W6 consensus metrics on corrupted cases (metric definitions v3)."""
    if not is_v3(run):
        return []
    return [
        {
            "condition": c,
            "false consensus (v3)": v["false_acceptance"].get("false_consensus"),
            "disagreement share (v3)": v["false_acceptance"].get("disagreement_share"),
            "observations (v3)": v["false_acceptance"].get("n_observations"),
        }
        for c, v in run["metrics"]["metrics"]["v3"]["correlated_failure"].items()
    ]
