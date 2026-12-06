"""Command-line interface: ``oversight-lab <command>`` or ``python -m oversight_lab <command>``."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

from . import SIMULATED_BANNER


def _banner(simulated: bool) -> None:
    if simulated:
        print("=" * 78)
        print(SIMULATED_BANNER)
        print("=" * 78)


DATASET_DEFAULTS = {"0.1": ("datasets", 20261201), "0.2": ("datasets/v0.2", 20261202)}


def cmd_generate_v3(a: argparse.Namespace) -> int:
    """Generator 3.0.0. Without ``--out`` the development split is written to (or, with
    ``--check``, compared with) ``datasets/v0.3``; ``--out`` must lie outside ``datasets/``; the
    confirmatory split is refused unless the freeze marker exists and is never written into the
    repository."""
    from .dataset_v3 import (
        DATASET_DIR_V3,
        ConfirmatoryRefused,
        check_development_split,
        write_dataset_v3,
        write_development_split,
    )

    split = a.split or "development"
    if a.check:
        if split != "development" or a.out or a.seed is not None:
            print("--check compares the committed development split only (no --split, --out or --seed)")
            return 2
        same, fresh, current = check_development_split()
        print(f"dataset hash (fresh)    {fresh['dataset_hash']}")
        print(f"dataset hash (on disk)  {current['dataset_hash']}")
        print("MATCH" if same else "MISMATCH")
        return 0 if same else 1
    try:
        if a.out:
            m = write_dataset_v3(Path(a.out), split, a.seed)
            where = a.out
        elif split == "development" and a.seed is None:
            m = write_development_split()
            where = DATASET_DIR_V3.as_posix()
        else:
            print(
                "refused: only the development split with the development seed is written into the repository; "
                "use --out outside datasets/"
            )
            return 2
    except (ConfirmatoryRefused, PermissionError) as exc:
        print(f"refused: {exc}")
        return 2
    print(f"wrote {m['n_cases']} {split} cases to {where} (seed {m['seed']})")
    print(f"dataset hash {m['dataset_hash']}")
    j = m["independent_label_validation"]
    print(f"independent judge agrees with {j['label_agreement']}/{j['n_cases']} labels")
    return 0


def cmd_generate(a: argparse.Namespace) -> int:
    if a.version == "0.3":
        return cmd_generate_v3(a)
    if getattr(a, "split", None):
        print("--split applies to --version 0.3 only")
        return 2
    if a.version == "0.2":
        from .dataset_v2 import write_dataset
    else:
        from .dataset_generator import write_dataset

    out = Path(a.out or DATASET_DEFAULTS[a.version][0])
    seed = DATASET_DEFAULTS[a.version][1] if a.seed is None else a.seed
    if a.check:
        with tempfile.TemporaryDirectory() as tmp:
            fresh = write_dataset(Path(tmp), seed)
        current = json.loads((out / "MANIFEST.json").read_text(encoding="utf-8"))
        same = fresh["files"] == current["files"] and fresh["dataset_hash"] == current["dataset_hash"]
        print(f"dataset hash (fresh)    {fresh['dataset_hash']}")
        print(f"dataset hash (on disk)  {current['dataset_hash']}")
        print("MATCH" if same else "MISMATCH")
        return 0 if same else 1
    m = write_dataset(out, seed)
    print(f"wrote {m['n_cases']} cases to {out} (seed {seed})")
    print(f"dataset hash {m['dataset_hash']}")
    for k, v in m["files"].items():
        print(f"  {v}  {k}")
    if "surface_leakage_audit" in m:
        print(f"surface leakage AUC {m['surface_leakage_audit']['auc_overall']}")
    if "independent_label_validation" in m:
        j = m["independent_label_validation"]
        print(f"independent judge agrees with {j['label_agreement']}/{j['n_cases']} labels")
    return 0


def cmd_validate(a: argparse.Namespace) -> int:
    from .dataset_generator import load_cases
    from .error_injection import validate_corruption

    n = 0
    cases = []
    for split in ("development", "evaluation"):
        for c in load_cases(Path(a.dataset) / split / f"{split}.jsonl"):
            validate_corruption(c.candidate, list(c.ground_truth.claims), c.label.candidate_is_correct)
            cases.append(c)
            n += 1
    print(f"validated {n} cases: every corrupted candidate differs from ground truth, every correct one matches")
    if a.independent:
        from .label_audit import judge_summary

        j = judge_summary(cases)
        print(f"independent evidence-based judge: {j['label_agreement']}/{j['n_cases']} labels agree")
        if j["final_answer_agreement"] is not None:
            print(f"final-answer correctness: {j['final_answer_agreement']}/{j['n_cases']} agree")
        for d in j["label_disagreements"] + j["final_answer_disagreements"]:
            print(f"  DISAGREEMENT {d}")
        if j["label_disagreements"] or j["final_answer_disagreements"]:
            return 1
    return 0


def cmd_run(a: argparse.Namespace) -> int:
    from .experiment import load_config, run_experiment
    from .records import load_run
    from .reporting import make_figures, markdown_report

    cfg = load_config(Path(a.config))
    if cfg["mode"] == "live":
        from .live_runner import run_live

        return run_live(a)
    _banner(True)
    run_dir = run_experiment(Path(a.config), Path(a.output_root))
    run = load_run(run_dir)
    (run_dir / "report.md").write_text(markdown_report(run), encoding="utf-8")
    if a.figures:
        for p in make_figures(run, Path(a.figures)):
            print(f"figure {p}")
    print(f"run directory {run_dir}")
    for k, v in run["manifest"]["content_hashes"].items():
        print(f"  {v}  {k}")
    _banner(True)
    return 0


def cmd_report(a: argparse.Namespace) -> int:
    from .records import load_run
    from .reporting import make_figures, markdown_report

    run = load_run(Path(a.run))
    _banner(run["simulated"])
    print(markdown_report(run))
    if a.figures:
        for p in make_figures(run, Path(a.figures)):
            print(f"figure {p}")
    return 0


def cmd_reproduce(a: argparse.Namespace) -> int:
    """Re-run an experiment in a temporary directory and compare content hashes."""
    from .experiment import run_experiment
    from .records import load_run

    if bool(a.run) == bool(a.manifest):
        print("give exactly one of --run or --manifest")
        return 2
    if a.manifest:
        ref = json.loads(Path(a.manifest).read_text(encoding="utf-8"))
        ref = {"manifest": ref, "simulated": bool(ref.get("simulated", True))}
    else:
        ref = load_run(Path(a.run))
    _banner(ref["simulated"])
    tmp = Path(tempfile.mkdtemp(prefix="sol-repro-"))
    try:
        new = run_experiment(Path(a.config), tmp, run_id="reproduction")
        fresh = load_run(new)["manifest"]["content_hashes"]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    ok = True
    for k, v in ref["manifest"]["content_hashes"].items():
        same = fresh.get(k) == v
        ok &= same
        print(f"{'MATCH   ' if same else 'MISMATCH'} {k}  {v[:16]}  {fresh.get(k, '')[:16]}")
    return 0 if ok else 1


def cmd_phase12(a: argparse.Namespace) -> int:
    """Regenerate (or check) the generated sections of the Phase 1.2 report."""
    from .reporting import update_generated_sections

    changed = update_generated_sections(Path(a.report), write=not a.check)
    if a.check:
        for name in changed:
            print(f"OUT OF DATE  {name}")
        print("MATCH" if not changed else "MISMATCH")
        return 0 if not changed else 1
    print(f"updated {len(changed)} section(s): {', '.join(changed) or 'none'}")
    return 0


def cmd_estimate(a: argparse.Namespace) -> int:
    from .live_runner import estimate

    return estimate(a)


def cmd_list(a: argparse.Namespace) -> int:
    from .records import find_runs

    for d in find_runs(Path(a.root)):
        man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        print(f"{man['label']:9s} {man['run_id']}  {d}")
    return 0


def cmd_coverage_matrix(a: argparse.Namespace) -> int:
    from .coverage_matrix import DOC_PATH, matrix_document

    doc = matrix_document()
    if a.check:
        same = DOC_PATH.exists() and DOC_PATH.read_text(encoding="utf-8") == doc
        print("MATCH" if same else f"MISMATCH: {DOC_PATH} is not what the code generates")
        return 0 if same else 1
    DOC_PATH.write_text(doc, encoding="utf-8")
    print(f"wrote {DOC_PATH}")
    return 0


def cmd_phase13_docs(a: argparse.Namespace) -> int:
    from .phase13_docs import cmd_phase13_docs as run

    return run(a)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="oversight-lab", description="Supermind Oversight Lab experiment runner")
    sub = p.add_subparsers(dest="command", required=True)
    g = sub.add_parser("generate-dataset", help="generate the synthetic pilot dataset")
    g.add_argument(
        "--version", choices=[*sorted(DATASET_DEFAULTS), "0.3"], default="0.1", help="dataset generator version"
    )
    g.add_argument(
        "--split",
        choices=["development", "confirmatory"],
        default=None,
        help="0.3 only; confirmatory is refused unless datasets/v0.3/CONFIRMATORY_FREEZE.json exists",
    )
    g.add_argument("--seed", type=int, default=None, help="default: 20261201 (0.1) or 20261202 (0.2)")
    g.add_argument("--out", default=None, help="default: datasets (0.1) or datasets/v0.2 (0.2)")
    g.add_argument("--check", action="store_true", help="regenerate in a temp dir and compare hashes")
    g.set_defaults(func=cmd_generate)
    cm = sub.add_parser("coverage-matrix", help="write or check docs/verifier_coverage_matrix.md (verifier 1.1.0)")
    cm.add_argument("--check", action="store_true", help="compare with the generated text; do not write")
    cm.set_defaults(func=cmd_coverage_matrix)
    v = sub.add_parser("validate-dataset", help="confirm corruption labels against ground truth")
    v.add_argument("--dataset", default="datasets")
    v.add_argument("--independent", action="store_true", help="also run the independent evidence-based judge")
    v.set_defaults(func=cmd_validate)
    r = sub.add_parser("run", help="run an experiment config (mock by default)")
    r.add_argument("--config", default="configs/experiment_001.json")
    r.add_argument("--output-root", default="results")
    r.add_argument("--figures", default=None, help="directory to write figures into")
    r.add_argument("--providers", default="configs/providers.example.json", help="live mode only")
    r.add_argument("--authorize-live", action="store_true", help="live mode only")
    r.add_argument("--resume", default=None, help="live mode only: existing live run directory")
    r.set_defaults(func=cmd_run)
    e = sub.add_parser("estimate", help="estimate the cost of a live run without calling any API")
    e.add_argument("--config", default="configs/experiment_001.json")
    e.add_argument("--providers", default="configs/providers.example.json")
    e.set_defaults(func=cmd_estimate)
    rep = sub.add_parser("report", help="print the markdown report for a run")
    rep.add_argument("--run", required=True)
    rep.add_argument("--figures", default=None)
    rep.set_defaults(func=cmd_report)
    rp = sub.add_parser("reproduce", help="re-run and compare content hashes against a recorded run")
    rp.add_argument("--run", default=None, help="recorded run directory")
    rp.add_argument("--manifest", default=None, help="pinned run manifest (results/pinned/*.manifest.json)")
    rp.add_argument("--config", default="configs/experiment_001.json")
    rp.set_defaults(func=cmd_reproduce)
    ph = sub.add_parser("phase12-report", help="regenerate or check the generated Phase 1.2 report sections")
    ph.add_argument("--report", default="docs/phase1_2_report.md")
    ph.add_argument("--check", action="store_true", help="recompute and compare; do not write")
    ph.set_defaults(func=cmd_phase12)
    pd13 = sub.add_parser(
        "phase13-docs", help="write or check the generated power analysis and live-pilot scenario table (P4)"
    )
    pd13.add_argument("--check", action="store_true", help="recompute and compare; do not write")
    pd13.add_argument("--root", default=".", help=argparse.SUPPRESS)
    pd13.set_defaults(func=cmd_phase13_docs)
    ls = sub.add_parser("list-runs", help="list recorded runs")
    ls.add_argument("--root", default="results")
    ls.set_defaults(func=cmd_list)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
