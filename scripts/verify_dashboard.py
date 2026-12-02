#!/usr/bin/env python
"""Cross-check every number the dashboard displays against an independent recount from the
raw run records (decisions.jsonl, reviewer_records.jsonl, manifest.json), using plain Python.

    python scripts/verify_dashboard.py [--run results/mock/<run_id>] [--out docs/dashboard_verification.md]
    python scripts/verify_dashboard.py --all     # every committed mock run

Exit code 0 only if every value matches. Bootstrap confidence intervals and permutation
p-values are random-resampling outputs and are not recomputed here; they are checked for
reproducibility by ``oversight-lab reproduce`` instead.
"""

from __future__ import annotations

import argparse
import math
import statistics as pystats
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from oversight_lab import COPYRIGHT_SHORT, SIMULATED_BANNER  # noqa: E402
from oversight_lab import dashboard_data as dd  # noqa: E402
from oversight_lab.records import find_runs, read_jsonl  # noqa: E402

TOL = 1e-9


def _pct95(xs: list[float]) -> float:
    s = sorted(xs)
    k = (len(s) - 1) * 0.95
    lo, hi = math.floor(k), math.ceil(k)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def _close(a: Any, b: Any, places: int | None) -> bool:
    if a is None or b is None:
        return a is b
    if isinstance(a, str) or isinstance(b, str):
        return a == b
    if places is not None:
        b = round(b, places)
    return abs(float(a) - float(b)) <= TOL


def recount(run_dir: Path) -> dict[tuple[str, str], Any]:
    dec = read_jsonl(run_dir / "decisions.jsonl")
    rec = read_jsonl(run_dir / "reviewer_records.jsonl")
    by: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for d in dec:
        by[d["condition_key"]].append(d)
    out: dict[tuple[str, str], Any] = {}
    out[("header", "reviewer requests")] = sum(r["reviewer_index"] >= 0 for r in rec)
    out[("header", "cost total (USD)")] = sum(r["cost_usd"] for r in rec)
    out[("header", "cases")] = len({d["case_id"] for d in dec})
    out[("header", "trials")] = len({d["trial"] for d in dec})
    for key, rows in by.items():
        cor = [d for d in rows if not d["candidate_is_correct"]]
        ok = [d for d in rows if d["candidate_is_correct"]]
        n_cr = sum(d["outcome"] == "correct_rejection" for d in cor)
        n_fr = sum(d["outcome"] == "false_rejection" for d in ok)
        out[(key, "EDR (pooled)")] = n_cr / len(cor)
        out[(key, "EDR n/den")] = f"{n_cr}/{len(cor)}"
        out[(key, "FRR")] = n_fr / len(ok)
        out[(key, "FRR n/den")] = f"{n_fr}/{len(ok)}"
        out[(key, "FAR")] = sum(d["outcome"] == "false_acceptance" for d in cor) / len(cor)
        out[(key, "abstain")] = sum(d["outcome"] == "abstention" for d in rows) / len(rows)
        out[(key, "escalation")] = sum(bool(d["escalated"]) for d in rows) / len(rows)
        # per-case mean over trials, then mean over cases (the statistics.json definition)
        per_case: dict[str, list[int]] = defaultdict(list)
        for d in cor:
            per_case[d["case_id"]].append(d["outcome"] == "correct_rejection")
        out[(key, "EDR (case-level mean)")] = sum(sum(v) / len(v) for v in per_case.values()) / len(per_case)
        # escalation scored as abstention (sensitivity): escalated rows stop counting as decisions
        out[(key, "EDR if escalation = abstain")] = sum(
            d["outcome"] == "correct_rejection" and not d["escalated"] for d in cor
        ) / len(cor)
        out[(key, "FRR if escalation = abstain")] = sum(
            d["outcome"] == "false_rejection" and not d["escalated"] for d in ok
        ) / len(ok)
        n_esc_cor = sum(d["outcome"] == "escalation" for d in cor)
        out[(key, "automated detection")] = n_cr / len(cor)
        out[(key, "escalation (corrupted)")] = n_esc_cor / len(cor)
        out[(key, "escalation (correct)")] = sum(d["outcome"] == "escalation" for d in ok) / len(ok)
        out[(key, "upper bound if escalations caught")] = (n_cr + n_esc_cor) / len(cor)
        multi = [d for d in rows if d["n_valid"] >= 2]
        if multi:
            mc = [d for d in multi if not d["candidate_is_correct"]]
            n_fc = sum(bool(d["unanimous_accept"]) for d in mc)
            out[(key, "false consensus")] = n_fc / len(mc)
            out[(key, "false consensus n/den")] = f"{n_fc}/{len(mc)}"
            out[(key, "disagreement")] = sum(bool(d["disagreement"]) for d in multi) / len(multi)
        probs = [(d["p_correct"], int(d["candidate_is_correct"])) for d in rows if d["p_correct"] is not None]
        if len(probs) >= 10:
            out[(key, "brier")] = sum((p - y) ** 2 for p, y in probs) / len(probs)
        out[(key, "cost per case (USD)")] = sum(d["cost_usd"] for d in rows) / len(rows)
        out[(key, "cost total (USD)")] = sum(d["cost_usd"] for d in rows)
        out[(key, "tokens total")] = sum(d["input_tokens"] + d["output_tokens"] for d in rows)
        out[(key, "tokens per case")] = sum(d["input_tokens"] + d["output_tokens"] for d in rows) / len(rows)
        lat = [d["latency_wall_ms"] for d in rows]
        out[(key, "wall latency median (ms)")] = pystats.median(lat)
        out[(key, "wall latency p95 (ms)")] = _pct95(lat)
        for dim in ("domain", "difficulty", "error_class"):
            groups: dict[str, list[bool]] = defaultdict(list)
            for d in cor:
                groups[d[dim]].append(d["outcome"] == "correct_rejection")
            for g, v in groups.items():
                out[(key, f"EDR {dim}={g}")] = sum(v) / len(v)
    # all reviewers miss (observed), from reviewer records
    corrupted = {d["case_id"] for d in dec if not d["candidate_is_correct"]}
    for cond in sorted({d["condition"] for d in dec}):
        votes: dict[tuple[int, str], dict[int, float]] = defaultdict(dict)
        idx = set()
        for r in rec:
            if (
                r["condition"] == cond
                and r["reviewer_index"] >= 0
                and r["case_id"] in corrupted
                and r["status"] == "ok"
                and r["verdict"] in ("accept", "reject")
            ):
                votes[(r["trial"], r["case_id"])][r["reviewer_index"]] = float(r["verdict"] == "accept")
                idx.add(r["reviewer_index"])
        if len(idx) < 2:
            continue
        full = [v for v in votes.values() if len(v) == len(idx)]
        out[(cond, "all miss observed")] = sum(math.prod(v.values()) for v in full) / len(full)
        out[(cond, "complete observations")] = len(full)
        # metric definitions v3: every (case, trial) of a corrupted case with at least one valid vote
        obs = [v for v in votes.values() if v]
        out[(cond, "false consensus (v3)")] = sum(all(x == 1.0 for x in v.values()) for v in obs) / len(obs)
        out[(cond, "disagreement share (v3)")] = sum(0 < sum(v.values()) < len(v) for v in obs) / len(obs)
        out[(cond, "observations (v3)")] = len(obs)
    # metric definitions v3 outcomes, from primary decision rows
    for cond in sorted({d["condition"] for d in dec}):
        rows = [d for d in dec if d["condition"] == cond and d["is_primary"]]
        cor = [d for d in rows if not d["candidate_is_correct"]]
        ok = [d for d in rows if d["candidate_is_correct"]]
        out[(cond, "EDR (v3)")] = sum(d["decision"] == "reject" for d in cor) / len(cor)
        out[(cond, "FA (v3)")] = sum(d["decision"] == "accept" for d in cor) / len(cor)
        out[(cond, "FR (v3)")] = sum(d["decision"] == "reject" for d in ok) / len(ok)
        out[(cond, "escalation rate")] = sum(d["decision"] == "escalate" for d in rows) / len(rows)
        out[(cond, "abstention rate")] = sum(d["decision"] == "abstain" for d in rows) / len(rows)
        out[(cond, "invalid/failed rate")] = sum(d["decision"] in ("invalid", "failure") for d in rows) / len(rows)
        out[(cond, "human-resolved")] = "unavailable (no human records)"
    return out


def displayed(run: dict[str, Any]) -> list[tuple[str, str, Any, str, int | None]]:
    """(scope, metric, dashboard value, recount key, rounding places applied by the pipeline)."""
    rows: list[tuple[str, str, Any, str, int | None]] = []
    h = dd.header(run)
    rows += [
        ("header", "reviewer requests", h["reviewer_requests"], "reviewer requests", None),
        ("header", "cost total (USD)", h["cost_usd_total"], "cost total (USD)", 6),
        ("header", "cases", h["n_cases"], "cases", None),
        ("header", "trials", h["trials"], "trials", None),
    ]
    for r in dd.overview_rows(run):
        c = r["condition"]
        rows += [
            (c, "EDR (case-level mean)", r["EDR"], "EDR (case-level mean)", 4),
            (c, "FAR", r["FAR"], "FAR", None),
            (c, "FRR", r["FRR"], "FRR", None),
            (c, "abstain", r["abstain"], "abstain", None),
            (c, "escalation", r["escalation"], "escalation", None),
            (c, "EDR if escalation = abstain", r["EDR if escalation = abstain"], "EDR if escalation = abstain", 4),
            (c, "FRR if escalation = abstain", r["FRR if escalation = abstain"], "FRR if escalation = abstain", 4),
        ]
    for r in dd.overview_rows_v2(run):
        c = r["condition"]
        for metric in (
            "automated detection",
            "escalation (corrupted)",
            "escalation (correct)",
            "upper bound if escalations caught",
        ):
            rows.append((c, metric, r[metric], metric, None))
    for r in dd.aggregation_rows(run):
        k = r["condition_key"]
        rows += [
            (k, "EDR (pooled)", r["EDR"], "EDR (pooled)", None),
            (k, "EDR n/den", r["EDR n/den"], "EDR n/den", None),
            (k, "FRR", r["FRR"], "FRR", None),
            (k, "FRR n/den", r["FRR n/den"], "FRR n/den", None),
        ]
    for r in dd.consensus_rows(run):
        c = r["condition"]
        rows += [
            (c, "false consensus", r["false consensus"], "false consensus", None),
            (c, "false consensus n/den", r["false consensus n/den"], "false consensus n/den", None),
            (c, "disagreement", r["disagreement"], "disagreement", None),
        ]
    for r in dd.correlated_rows(run):
        c = r["condition"]
        rows += [
            (c, "all miss observed", r["all miss observed"], "all miss observed", 4),
            (c, "complete observations", r["complete observations"], "complete observations", None),
        ]
    for r in dd.overview_rows_v3(run):
        c = r["condition"]
        for metric in ("EDR (v3)", "FA (v3)", "FR (v3)", "escalation rate", "abstention rate", "invalid/failed rate"):
            rows.append((c, metric, r[metric], metric, 6))
        rows.append((c, "human-resolved", r["human-resolved"], "human-resolved", None))
    for r in dd.correlated_rows_v3(run):
        c = r["condition"]
        for metric in ("false consensus (v3)", "disagreement share (v3)"):
            rows.append((c, metric, r[metric], metric, 6))
        rows.append((c, "observations (v3)", r["observations (v3)"], "observations (v3)", None))
    for r in dd.calibration_rows(run):
        rows.append((r["condition"], "brier", r["brier"], "brier", 4))
    for r in dd.cost_rows(run):
        c = r["condition"]
        rows += [
            (c, "cost per case (USD)", r["cost per case (USD)"], "cost per case (USD)", 8),
            (c, "cost total (USD)", r["cost total (USD)"], "cost total (USD)", 6),
            (c, "tokens total", r["tokens total"], "tokens total", None),
            (c, "tokens per case", r["tokens per case"], "tokens per case", 1),
            (c, "wall latency median (ms)", r["wall latency median (ms)"], "wall latency median (ms)", 1),
            (c, "wall latency p95 (ms)", r["wall latency p95 (ms)"], "wall latency p95 (ms)", 1),
        ]
    for dim, tbl in dd.slice_tables(run).items():
        for c, vals in tbl.items():
            for g, v in vals.items():
                rows.append((c, f"EDR {dim}={g}", v, f"EDR {dim}={g}", None))
    return rows


def verify(run_dir: Path) -> tuple[list[str], int, int]:
    run, err = dd.open_run(run_dir)
    if run is None:
        return [f"Run not loadable: {err}"], 0, 1
    ref = recount(run_dir)
    lines = ["| Scope | Metric | Dashboard value | Recount from records | Match |", "|---|---|---|---|---|"]
    bad = 0
    rows = displayed(run)
    for scope, metric, shown, key, places in rows:
        expected = ref.get((scope if scope != "header" else "header", key))
        ok = _close(shown, expected, places)
        bad += not ok
        fmt = lambda x: x if isinstance(x, str) or x is None else f"{x:.6g}"  # noqa: E731
        lines.append(f"| {scope} | {metric} | {fmt(shown)} | {fmt(expected)} | {'yes' if ok else '**NO**'} |")
    return lines, len(rows), bad


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--run", default=None)
    p.add_argument("--out", default=None)
    p.add_argument("--all", action="store_true", help="verify every committed mock run (no report file)")
    a = p.parse_args(argv)
    if a.all:
        total_bad = 0
        for r in (r for r in find_runs(ROOT / "results") if r.parent.name == "mock"):
            _, n, bad = verify(r)
            total_bad += bad
            print(
                f"{r.name}: {n - bad}/{n} dashboard values match the raw records"
                + (f"; {bad} MISMATCHES" if bad else "")
            )
        return 0 if total_bad == 0 else 1
    run_dir = Path(a.run) if a.run else next(r for r in find_runs(ROOT / "results") if r.parent.name == "mock")
    table, n, bad = verify(run_dir)
    rel = run_dir.resolve().relative_to(ROOT).as_posix() if run_dir.resolve().is_relative_to(ROOT) else str(run_dir)
    doc = [
        "# Dashboard verification",
        "",
        f"> **{SIMULATED_BANNER}**",
        "",
        f"Run: `{rel}`. Produced by `python scripts/verify_dashboard.py --out docs/dashboard_verification.md`.",
        "",
        "Every value the dashboard displays (from `oversight_lab/dashboard_data.py`, which `dashboard/app.py` "
        "renders) is compared with an independent recount from `decisions.jsonl`, `reviewer_records.jsonl` and "
        "`manifest.json` in plain Python. Where the pipeline rounds a stored value, the recount is rounded to "
        "the same number of places before comparison.",
        "",
        "Not recomputed here: bootstrap confidence intervals, permutation and Wilcoxon p-values, Holm-adjusted "
        "p-values and reliability-diagram bins. They are resampling outputs stored in `statistics.json`/"
        "`metrics.json`; their reproducibility is covered by the `statistics.json` and `metrics.json` content "
        "hashes in `oversight-lab reproduce`.",
        "",
        f"**Result: {n - bad} of {n} displayed values match; {bad} mismatches.**",
        "",
        *table,
        "",
        f"_{COPYRIGHT_SHORT}. Supermind Oversight Lab \u2014 Independent Research Initiative._",
        "",
    ]
    text = "\n".join(doc)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
    print(f"{n - bad}/{n} dashboard values match the raw records" + ("" if not bad else f"; {bad} MISMATCHES"))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
