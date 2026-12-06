"""Generated Phase 1.3 P4 documents: the power update and the live-pilot scenario table.

* :func:`power_document` writes ``docs/power_analysis_phase1_3.md`` in full. It recomputes the
  Phase 1.2 power machinery (``statistics.power_paired_normal``, ``mde_paired_normal``,
  ``sd_for_trials``, ``simulate_power``) for the three proposed primaries H1-H3 of the draft
  confirmatory protocol, calibrated from the SIMULATED experiment_003 records (Dataset 0.3
  development split, mock reviewers) plus an explicit sensitivity range. N stays a table: it is
  not frozen (founder decision F7) and no real-model variance exists.
* :func:`pilot_block` renders the scenario table of ``docs/live_pilot_proposal.md`` from the
  output of ``oversight-lab estimate`` on each scenario config (no transport, no network).

``oversight-lab phase13-docs --check`` regenerates both and compares them with the files.

Research direction and proposed frameworks: Mariusz Swita. Copyright (c) 2026 Mariusz Swita.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
from pathlib import Path
from typing import Any

import pandas as pd
import scipy.stats as sps

from .spec_p13 import REPO_ROOT
from .statistics import (
    SENSITIVITY_SD,
    mde_paired_normal,
    power_paired_normal,
    sd_for_trials,
    simulate_power,
)

POWER_DOC = Path("docs") / "power_analysis_phase1_3.md"
PILOT_DOC = Path("docs") / "live_pilot_proposal.md"
CALIBRATION_RUN = Path("results") / "mock" / "experiment_003-mock-20261202T010323Z-59f24ed7"
SIZES = (200, 400, 600, 1000)
EFFECTS = (0.05, 0.10, 0.15)
FAMILY = 3
ALPHA = 0.05
FR_MARGIN = 0.05
# H3 weights are founder decision F8. These are ILLUSTRATIVE ONLY, so the loss SD can be shown.
ILLUSTRATIVE_WEIGHTS = {"false_acceptance": 1.0, "false_rejection": 1.0, "human_needed": 0.25}
SCENARIOS = ("smoke", "economical", "recommended", "expanded")
BEGIN = "<!-- BEGIN GENERATED: pilot scenarios (oversight-lab phase13-docs) -->"
END = "<!-- END GENERATED: pilot scenarios -->"

PRIMARIES: tuple[dict[str, Any], ...] = (
    {
        "id": "H1",
        "a": "C",
        "b": "B",
        "score": "false_acceptance",
        "unit": "corrupted",
        "estimand": "majority false acceptance on corrupted cases, C_k minus the mean of B_f (lower is better)",
        "calibration": "C (5 mock families) minus B (5 x mock-alpha); exp003 has one same-model ensemble, "
        "so this stands in for C_k minus the mean of B_f",
    },
    {
        "id": "H2",
        "a": "D",
        "b": "A",
        "score": "automated_detection",
        "unit": "corrupted",
        "estimand": "automated detection on corrupted cases, D minus A (same model, single reviewer)",
        "calibration": "D minus A (mock-alpha)",
    },
    {
        "id": "H3",
        "a": "F",
        "b": "D",
        "score": "loss",
        "unit": "all",
        "estimand": "per-observation loss L = w_FA*FA + w_FR*FR + w_esc*(escalation, abstention or invalid), "
        "F minus D, over all cases (weights: F8, open)",
        "calibration": "F minus D (mock-alpha), loss with ILLUSTRATIVE weights 1 / 1 / 0.25",
    },
)


def _score(d: pd.DataFrame, score: str) -> pd.Series:
    o = d["outcome"]
    if score == "false_acceptance":
        return (o == "false_acceptance").astype(float)
    if score == "automated_detection":
        return (o == "correct_rejection").astype(float)
    if score == "false_rejection":
        return (o == "false_rejection").astype(float)
    if score == "loss":
        w = ILLUSTRATIVE_WEIGHTS
        human = o.isin(["escalation", "abstention", "invalid_response"])
        return (
            w["false_acceptance"] * (o == "false_acceptance")
            + w["false_rejection"] * (o == "false_rejection")
            + w["human_needed"] * human
        ).astype(float)
    raise ValueError(f"unknown score {score!r}")


def variance_components(decisions: pd.DataFrame, a: str, b: str, score: str, unit: str) -> dict[str, Any]:
    """Per-case paired differences a - b over trials: between- and within-case SD (as Phase 1.2)."""
    d = decisions[decisions["condition_key"].isin([a, b])]
    if unit == "corrupted":
        d = d[~d["candidate_is_correct"]]
    elif unit == "correct":
        d = d[d["candidate_is_correct"]]
    d = d.assign(s=_score(d, score))
    wide = d.pivot_table(index=["case_id", "trial"], columns="condition_key", values="s", aggfunc="mean")
    trials = int(d["trial"].nunique())
    diff = (wide[a] - wide[b]).rename("d").reset_index()
    g = diff.groupby("case_id")["d"]
    within = float(g.var(ddof=1).mean()) if trials > 1 else 0.0
    between = max(0.0, float(g.mean().var(ddof=1)) - within / trials)
    return {
        "n_cases": int(g.ngroups),
        "trials": trials,
        "observed_difference": round(float(g.mean().mean()), 4),
        "sigma_between": round(between**0.5, 4),
        "sigma_within": round(within**0.5, 4),
        "sd_T3": round(sd_for_trials(between**0.5, within**0.5, 3), 4),
    }


def _units(n_total: int, unit: str) -> int:
    return n_total // 2 if unit == "corrupted" else n_total


def power_inputs(root: Path = REPO_ROOT) -> dict[str, Any]:
    dec = pd.read_json(root / CALIBRATION_RUN / "decisions.jsonl", lines=True)
    cal = {p["id"]: variance_components(dec, p["a"], p["b"], p["score"], p["unit"]) for p in PRIMARIES}
    fr = variance_components(dec, "D", "A", "false_rejection", "correct")
    return {"calibration": cal, "fr_guardrail": fr}


def power_noninferiority(margin: float, sd: float, n: int, alpha: float = ALPHA, true_diff: float = 0.0) -> float:
    """One-sided non-inferiority power (normal approximation) for an increase no larger than ``margin``."""
    if sd <= 0:
        return 1.0
    z = float(sps.norm.ppf(1 - alpha))
    return float(sps.norm.cdf((margin - true_diff) * n**0.5 / sd - z))


def _f(x: float, nd: int = 2) -> str:
    return f"{x:.{nd}f}"


def power_document(root: Path = REPO_ROOT) -> str:
    inp = power_inputs(root)
    cal, fr = inp["calibration"], inp["fr_guardrail"]
    L: list[str] = []
    a = L.append
    a("# Phase 1.3 updated power analysis (PROPOSED planning aid; SIMULATED calibration)")
    a("")
    a("Research direction and proposed frameworks: Mariusz Swita. Copyright (c) 2026 Mariusz Swita.")
    a("All rights reserved. No license has been granted.")
    a("")
    a("> **Generated file.** `oversight-lab phase13-docs` writes it and `oversight-lab phase13-docs --check`")
    a("> (also run by `tests/test_phase13_p4.py`) fails if it differs from what the code produces. Do not edit")
    a("> it by hand. **Every variance below comes from mock reviewers (SIMULATED). No real-model variance")
    a("> exists; N is not frozen (founder decision F7).**")
    a("")
    a("## 1. What is computed")
    a("")
    a(
        "The three proposed primaries of the [draft confirmatory protocol](confirmatory_protocol_draft.md) "
        "are each a two-sided paired comparison of per-case mean differences over T trials, in a family of "
        f"m = {FAMILY} with Holm correction at alpha = {ALPHA}. Power uses the Phase 1.2 machinery in "
        "`oversight_lab/statistics.py`: the normal approximation at alpha/m (the first Holm step, so a lower "
        "bound on each Holm-adjusted comparison's power), `sd_diff(T) = sqrt(sigma_between^2 + "
        "sigma_within^2 / T)`, and the logit-normal Monte Carlo `simulate_power`."
    )
    a("")
    a(
        "Calibration source: `" + CALIBRATION_RUN.as_posix() + "` (SIMULATED experiment_003, Dataset 0.3 "
        "development split, 200 cases, 3 trials). The mock reviewers' variance is a property of the simulator, "
        "not of any real model, so the sensitivity rows (SD 0.25-0.55, as in Phase 1.2) carry the real planning "
        "weight until a live pilot measures variance."
    )
    a("")
    a("| Primary | Estimand | Unit | Calibration contrast |")
    a("|---|---|---|---|")
    for p in PRIMARIES:
        a(f"| {p['id']} | {p['estimand']} | {p['unit']} cases | {p['calibration']} |")
    a("")
    a("## 2. Variance components from the SIMULATED calibration run")
    a("")
    a("| Primary | Cases | Trials | Observed mock difference | sigma_between | sigma_within | sd_diff (T=3) |")
    a("|---|---|---|---|---|---|---|")
    for p in PRIMARIES:
        c = cal[p["id"]]
        a(
            f"| {p['id']} | {c['n_cases']} | {c['trials']} | {c['observed_difference']:+.4f} | "
            f"{c['sigma_between']:.4f} | {c['sigma_within']:.4f} | {c['sd_T3']:.4f} |"
        )
    a(
        f"| H2 FR guardrail (D minus A, false rejection, correct cases) | {fr['n_cases']} | {fr['trials']} | "
        f"{fr['observed_difference']:+.4f} | {fr['sigma_between']:.4f} | {fr['sigma_within']:.4f} | {fr['sd_T3']:.4f} |"
    )
    a("")
    a(
        "The observed mock differences are not effect estimates: in mock mode the effect sizes are inputs of "
        "the simulator (Phase 1.2 report, limitation 11). Only the SDs are used, and only as one row next to the "
        "sensitivity range. The H3 row uses illustrative weights (FA 1, FR 1, escalation/abstention/invalid 0.25); "
        "its SD changes with the weights the founder sets (F8)."
    )
    a("")
    a("## 3. Power by N (normal approximation, two-sided, alpha/3 = first Holm step)")
    a("")
    a(
        "N is the number of **confirmatory cases** (half corrupted). H1 and H2 are defined on corrupted cases, "
        "so they use N/2 paired units; H3 uses all N cases. Effects are absolute differences (H1, H2: "
        "proportions, so 0.10 = 10 percentage points; H3: loss units). MDE = smallest difference detectable "
        "with 80% power. The minimum meaningful effect proposed in the protocol is 10 pp (PROPOSED)."
    )
    a("")
    for p in PRIMARIES:
        c = cal[p["id"]]
        sds = {f"calibrated mock (T=3) {c['sd_T3']:.3f}": float(c["sd_T3"]), **SENSITIVITY_SD}
        a(f"### {p['id']}")
        a("")
        a("| SD scenario | N | units | power 5 pp | power 10 pp | power 15 pp | MDE (80%) | MDE, m=1 |")
        a("|---|---|---|---|---|---|---|---|")
        for name, sd in sds.items():
            for n in SIZES:
                u = _units(n, p["unit"])
                pw = [power_paired_normal(e, sd, u, ALPHA, FAMILY) for e in EFFECTS]
                a(
                    f"| {name} | {n} | {u} | {_f(pw[0])} | {_f(pw[1])} | {_f(pw[2])} | "
                    f"{_f(mde_paired_normal(sd, u, ALPHA, FAMILY), 3)} | {_f(mde_paired_normal(sd, u, ALPHA, 1), 3)} |"
                )
        a("")
    a("## 4. Effect of the number of trials T (calibrated SDs, N = 600)")
    a("")
    a("| Primary | T | sd_diff | power 10 pp (m=3) | MDE (80%, m=3) |")
    a("|---|---|---|---|---|")
    for p in PRIMARIES:
        c = cal[p["id"]]
        u = _units(600, p["unit"])
        for t in (1, 3, 5, 10):
            sd = sd_for_trials(float(c["sigma_between"]), float(c["sigma_within"]), t)
            a(
                f"| {p['id']} | {t} | {sd:.3f} | {_f(power_paired_normal(0.10, sd, u, ALPHA, FAMILY))} | "
                f"{_f(mde_paired_normal(sd, u, ALPHA, FAMILY), 3)} |"
            )
    a("")
    a("## 5. H2 false-rejection guardrail (non-inferiority, one-sided alpha = 0.05, margin 5 pp, true difference 0)")
    a("")
    a("| SD scenario | N | correct cases | power |")
    a("|---|---|---|---|")
    fr_sds = {f"calibrated mock (T=3) {fr['sd_T3']:.3f}": float(fr["sd_T3"]), "0.15": 0.15, "0.25": 0.25, "0.35": 0.35}
    for name, sd in fr_sds.items():
        for n in SIZES:
            a(f"| {name} | {n} | {n // 2} | {_f(power_noninferiority(FR_MARGIN, sd, n // 2))} |")
    a("")
    a(
        "H2 is supported only if detection is superior (Holm-adjusted) **and** the guardrail shows non-inferiority. "
        "The joint power is at most the smaller of the two."
    )
    a("")
    a("## 6. Monte Carlo check with repeated trials and abstention (detection-type outcome)")
    a("")
    a(
        "`simulate_power`: logit-normal case effects (sigma_case 1.0, sigma_inter 0.7), base rate 0.6, effect "
        "10 pp on the decisive rate, 400 replicates per cell, paired t-test at alpha/3. Abstention is not "
        "detection, so the reported effect shrinks to (1 - a) x 10 pp. This applies to H1 and H2 (proportions on "
        "corrupted cases)."
    )
    a("")
    a("| N | units | T | abstention | power | reported effect | mean SD of case differences |")
    a("|---|---|---|---|---|---|---|")
    k = 0
    for n in (400, 600):
        for t, ab in ((3, 0.0), (1, 0.0), (3, 0.10), (3, 0.25)):
            r = simulate_power(0.10, n // 2, trials=t, abstention=ab, m=FAMILY, reps=400, seed=20261203 + k)
            k += 1
            a(
                f"| {n} | {n // 2} | {t} | {ab:.2f} | {_f(r['power'])} | {r['reported_effect']:.4f} | "
                f"{r['sd_case_difference']:.4f} |"
            )
    a("")
    a("## 7. Response reuse (pooled design)")
    a("")
    a(
        "The mock run draws every condition's responses independently (the mock call key includes the condition), "
        "so the SDs above correspond to the `disjoint` reuse policy. Under the proposed `shared` pool "
        "(`oversight_lab/pilot.py`), conditions that use the same response slot are positively correlated: A is "
        "the first replicate of B_f, C_k uses the first replicate of each family, and F reuses D's response, so "
        "F minus D differs only where the verifier and the escalation rule change the outcome. Positive "
        "correlation lowers the SD of a paired difference (Var(a - b) = Var(a) + Var(b) - 2 Cov(a, b)), so the "
        "tables are conservative for the shared design, but the size of the reduction is not estimable from mock "
        "data. Reuse also means the three primaries are not independent tests; Holm does not require independence."
    )
    a("")
    a("## 8. Reading the tables")
    a("")
    pc = power_paired_normal(0.10, 0.35, 300, ALPHA, FAMILY)
    pv = power_paired_normal(0.10, 0.55, 300, ALPHA, FAMILY)
    a(
        "* The 600-case confirmatory split specified for Dataset 0.3 gives 300 corrupted units for H1 and H2: "
        f"power for 10 pp is {pc:.2f} at the central SD (0.35) and {pv:.2f} at the very high SD (0.55), each a "
        "lower bound under Holm. Abstention and invalid responses reduce it (section 6)."
    )
    a(
        "* N is a decision for after the live pilot (F7): the pilot's purpose is to replace the SIMULATED rows "
        "with measured sigma_between and sigma_within for each primary, plus abstention and invalid rates."
    )
    a(
        "* Different providers are not assumed to be independent reviewers. H1's unit is the model family, and "
        "family independence is measured (correlated-failure metrics), not assumed."
    )
    a("")
    return "\n".join(L)


def _estimate_output(root: Path, name: str) -> tuple[int, str]:
    from .live_runner import estimate

    ns = argparse.Namespace(
        config=str(root / "configs" / f"pilot_{name}.json"),
        providers=str(root / "configs" / f"providers.pilot_{name}.json"),
    )
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = estimate(ns)
    return code, buf.getvalue()


def parse_estimate(out: str) -> dict[str, Any]:
    """Split the printed estimate into the per-condition estimate and the pilot plan."""
    naive = json.loads(out[: out.index("limits:")])
    start = out.index("{", out.index("pilot plan"))
    plan = json.loads(out[start : out.rindex("}") + 1])
    return {"naive": naive, "plan": plan, "last_line": out.strip().splitlines()[-1]}


def scenario_results(root: Path = REPO_ROOT) -> dict[str, dict[str, Any]]:
    res = {}
    for name in SCENARIOS:
        code, out = _estimate_output(root, name)
        res[name] = {"exit": code, **parse_estimate(out)}
    return res


def pilot_block(root: Path = REPO_ROOT) -> str:
    res = scenario_results(root)
    L = [BEGIN, ""]
    a = L.append
    a(
        "| Scenario | Dev cases (corrupted) | Families | Pool slots per case and trial | Trials | Requests "
        "| With 10% retry allowance | Expected $ | Upper-bound $ | Ceilings ($ / requests) | Sequential hours "
        "(1-6 s per call) |"
    )
    a("|---|---|---|---|---|---|---|---|---|---|---|")
    for name in SCENARIOS:
        sc = res[name]["plan"]["scenario"]
        fams = ", ".join(sorted(sc["per_model"]))
        h = sc["sequential_hours"]
        a(
            f"| {name} | {sc['n_cases']} ({sc['n_corrupted']}) | {fams} | {sc['unique_pool_slots']} | {sc['trials']} | "
            f"{sc['planned_requests']:,} | {sc['requests_with_retry_allowance']:,} | {sc['expected_usd']:.2f} | "
            f"{sc['upper_bound_usd']:.2f} | {sc['ceiling_usd']:,.0f} / {sc['request_ceiling']:,} | {h[0]}-{h[1]} |"
        )
    a("")
    a("Per model (expected $ / upper-bound $ / requests):")
    a("")
    a("| Scenario | Model key | Requests | Expected $ | Upper-bound $ |")
    a("|---|---|---|---|---|")
    for name in SCENARIOS:
        for m, r in res[name]["plan"]["scenario"]["per_model"].items():
            a(f"| {name} | `{m}` | {r['requests']:,} | {r['expected_usd']:.2f} | {r['upper_usd']:.2f} |")
    a("")
    a("Prompt tokens by evidence view (repo estimator, about 4 characters per token):")
    a("")
    a("| Scenario | none (evidence-blind) mean / max | primary mean / max | primary and second-source mean / max |")
    a("|---|---|---|---|")
    for name in SCENARIOS:
        pt = res[name]["plan"]["scenario"]["prompt_tokens"]

        def cell(ev: str, pt: dict[str, Any] = pt) -> str:
            return f"{pt[ev]['mean']} / {pt[ev]['max']}" if ev in pt else "-"

        a(f"| {name} | {cell('none')} | {cell('primary')} | {cell('primary_and_independent')} |")
    a("")
    a("What `oversight-lab estimate` prints for each config (exit status and last line):")
    a("")
    a("| Scenario | Exit | Per-condition execution estimate (requests / upper-bound $) | Last line |")
    a("|---|---|---|---|")
    for name in SCENARIOS:
        r = res[name]
        last = r["last_line"] if not r["last_line"].startswith("}") else "(pilot plan JSON; no refusal)"
        a(f"| {name} | {r['exit']} | {r['naive']['calls']:,} / {r['naive']['usd_upper_bound']:.2f} | {last} |")
    a("")
    a(END)
    return "\n".join(L)


def replace_block(text: str, block: str) -> str:
    if BEGIN not in text or END not in text:
        raise ValueError(f"{PILOT_DOC} has no generated pilot-scenario block")
    head, rest = text.split(BEGIN, 1)
    _, tail = rest.split(END, 1)
    return head + block + tail


def cmd_phase13_docs(a: argparse.Namespace) -> int:
    root = Path(a.root)
    want = {POWER_DOC: power_document(root)}
    pilot_path = root / PILOT_DOC
    want[PILOT_DOC] = replace_block(pilot_path.read_text(encoding="utf-8"), pilot_block(root))
    changed = [p for p, t in want.items() if not (root / p).exists() or (root / p).read_text(encoding="utf-8") != t]
    if a.check:
        for p in changed:
            print(f"MISMATCH: {p} is not what the code generates")
        print("MATCH" if not changed else "MISMATCH")
        return 0 if not changed else 1
    for p, t in want.items():
        (root / p).write_text(t, encoding="utf-8")
    print(f"wrote {', '.join(str(p) for p in want)}")
    return 0
