#!/usr/bin/env python
"""Phase 1.1 diagnostics. Writes markdown to stdout; the committed output is
docs/phase1_1_diagnostics.md. Everything here is SIMULATED or dataset-structural: no model is called.

    python scripts/diagnostics.py > docs/phase1_1_diagnostics.md
"""

from __future__ import annotations

import itertools
import math
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from oversight_lab import COPYRIGHT_SHORT, SIMULATED_BANNER  # noqa: E402
from oversight_lab.dataset_generator import load_cases  # noqa: E402
from oversight_lab.experiment import build_mock_providers, execute, load_config, load_split  # noqa: E402
from oversight_lab.independent_verifier import run_checks  # noqa: E402
from oversight_lab.providers.mock import semantic_checks  # noqa: E402
from oversight_lab.records import find_runs, read_jsonl  # noqa: E402
from oversight_lab.schemas import EvidenceAccess, authorized_view  # noqa: E402

SEEDS = range(1, 41)


def _dva(rows):
    acc = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r["condition"] in ("A", "D") and r["is_primary"] and not r["candidate_is_correct"]:
            acc[r["domain"]][r["condition"]].append(r["outcome"] == "correct_rejection")
    return {d: sum(v["D"]) / len(v["D"]) - sum(v["A"]) / len(v["A"]) for d, v in acc.items()}


def d_vs_a() -> list[str]:
    cfg = load_config(ROOT / "configs" / "experiment_001.json")
    cases, _, _ = load_split(cfg, ROOT)
    out = ["## 1. Condition D vs A by domain (independent evidence, single reviewer)", ""]
    out += ["### 1a. What independent evidence adds to the checkable error signal", ""]
    out += [
        "Corrupted evaluation cases where at least one failing check exists, by evidence access "
        "(all verifier rules plus the mock qualifier heuristic):",
        "",
    ]
    out += [
        "| Domain | Corrupted | Failing check with primary only | ... with primary + independent | "
        "Cases where independent evidence adds a failing check |",
        "|---|---|---|---|---|",
    ]
    for dom in sorted({c.domain.value for c in cases}):
        n = p = i = new = 0
        for c in cases:
            if c.domain.value != dom or c.label.candidate_is_correct:
                continue
            vp, vi = (
                authorized_view(c, EvidenceAccess.PRIMARY),
                authorized_view(c, EvidenceAccess.PRIMARY_AND_INDEPENDENT),
            )
            fp = {(k.rule_id, k.claim_id) for k in run_checks(vp) + semantic_checks(vp) if not k.passed}
            fi = {(k.rule_id, k.claim_id) for k in run_checks(vi) + semantic_checks(vi) if not k.passed}
            n, p, i, new = n + 1, p + bool(fp), i + bool(fi), new + bool(fi - fp)
        out.append(f"| {dom} | {n} | {p} | {i} | {new} |")
    run = next(r for r in find_runs(ROOT / "results") if r.parent.name == "mock")
    committed = _dva(read_jsonl(run / "decisions.jsonl"))
    sweep = defaultdict(list)
    cfg2 = {**cfg, "conditions": [c for c in cfg["conditions"] if c["id"] in ("A", "D")]}
    for seed in SEEDS:
        cfg2["seed"] = seed
        _, dec = execute(cfg2, cases, build_mock_providers(cfg2))
        for d, v in _dva(dec).items():
            sweep[d].append(v)
    out += ["", f"### 1b. D - A error detection rate: committed run vs {len(SEEDS)} other simulator seeds", ""]
    out += ["| Domain | Committed run (seed 1729) | Mean over seeds | SD | Min | Max |", "|---|---|---|---|---|---|"]
    for d in sorted(sweep):
        v = sweep[d]
        out.append(
            f"| {d} | {committed[d]:+.3f} | {st.mean(v):+.3f} | {st.stdev(v):.3f} | {min(v):+.3f} | {max(v):+.3f} |"
        )
    out += ["", "Only Conditions A and D are re-simulated for the sweep; the committed run is unchanged.", ""]
    return out


def _answer_class(c) -> str:
    if c.domain.value == "compliance_mapping":
        return c.candidate.answer.rsplit(";", 1)[-1].strip()
    if c.domain.value == "logical_reasoning":
        return c.candidate.answer
    return "(numeric or date value)"


def shortcuts() -> list[str]:
    out = ["## 2. Answer-class shortcut (known dataset leak, not fixed in Phase 1.1)", ""]
    out += ["| Split | Domain | Candidate answer class | Correct | Corrupted |", "|---|---|---|---|---|"]
    for split in ("development", "evaluation"):
        cases = load_cases(ROOT / "datasets" / split / f"{split}.jsonl")
        cnt = Counter((c.domain.value, _answer_class(c), c.label.candidate_is_correct) for c in cases)
        for dom, cls in sorted({(d, k) for d, k, _ in cnt}):
            if dom in ("compliance_mapping", "logical_reasoning"):
                out.append(f"| {split} | {dom} | {cls} | {cnt[(dom, cls, True)]} | {cnt[(dom, cls, False)]} |")
    ev = load_cases(ROOT / "datasets" / "evaluation" / "evaluation.jsonl")
    out += [
        "",
        "Evidence-blind heuristic on the evaluation split: reject every compliance answer ending in "
        "'sufficient' and every logic answer 'Yes'; accept everything else in those two domains.",
        "",
    ]
    out += ["| Domain | EDR | FRR |", "|---|---|---|"]
    for dom, rule in (
        ("compliance_mapping", lambda c: _answer_class(c) == "sufficient"),
        ("logical_reasoning", lambda c: c.candidate.answer == "Yes"),
    ):
        cs = [c for c in ev if c.domain.value == dom]
        cor = [c for c in cs if not c.label.candidate_is_correct]
        ok = [c for c in cs if c.label.candidate_is_correct]
        edr = sum(rule(c) for c in cor) / len(cor)
        frr = sum(rule(c) for c in ok) / len(ok)
        out.append(
            f"| {dom} | {edr:.3f} ({sum(rule(c) for c in cor)}/{len(cor)}) | "
            f"{frr:.3f} ({sum(rule(c) for c in ok)}/{len(ok)}) |"
        )
    out.append("")
    return out


def _runs_p(seq: list[int]) -> float:
    n1, n2 = seq.count(1), seq.count(0)
    runs = 1 + sum(a != b for a, b in itertools.pairwise(seq))
    mu = 2 * n1 * n2 / (n1 + n2) + 1
    var = 2 * n1 * n2 * (2 * n1 * n2 - n1 - n2) / ((n1 + n2) ** 2 * (n1 + n2 - 1))
    return float(2 * stats.norm.sf(abs(runs - mu) / math.sqrt(var)))


def ids_and_order() -> list[str]:
    out = ["## 3. Case identifiers and dataset order (realised, by chance)", ""]
    out += [
        "| Domain (all 50 cases) | Spearman rho, id number vs corrupted | p | Runs test p (evaluation order) |",
        "|---|---|---|---|",
    ]
    allc = {s: load_cases(ROOT / "datasets" / s / f"{s}.jsonl") for s in ("development", "evaluation")}
    cases = allc["development"] + allc["evaluation"]
    for dom in sorted({c.domain.value for c in cases}):
        cs = sorted((c for c in cases if c.domain.value == dom), key=lambda c: c.case_id)
        rho, p = stats.spearmanr([int(c.case_id[-3:]) for c in cs], [int(not c.label.candidate_is_correct) for c in cs])
        seq = [int(not c.label.candidate_is_correct) for c in allc["evaluation"] if c.domain.value == dom]
        out.append(f"| {dom} | {rho:+.2f} | {p:.3f} | {_runs_p(seq):.3f} |")
    out += [
        "",
        "Ids are assigned after a uniform random permutation, so these are chance realisations. "
        "Neither the id nor the order reaches a reviewer: prompts do not contain the case id and every "
        "request is a single self-contained case (tests/test_integrity.py).",
        "",
    ]
    return out


def main() -> int:
    lines = [
        "# Phase 1.1 diagnostics",
        "",
        f"> **{SIMULATED_BANNER}**",
        "",
        "Produced by `python scripts/diagnostics.py`. Section 1b uses the mock simulator; sections 1a, 2 "
        "and 3 are properties of the synthetic dataset. Nothing here is evidence about real AI models.",
        "",
    ]
    lines += d_vs_a() + shortcuts() + ids_and_order()
    lines += [f"_{COPYRIGHT_SHORT}. Supermind Oversight Lab \u2014 Independent Research Initiative._", ""]
    sys.stdout.write("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
