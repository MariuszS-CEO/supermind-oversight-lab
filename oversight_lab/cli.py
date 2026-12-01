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


def cmd_generate(a: argparse.Namespace) -> int:
    from .dataset_generator import write_dataset

    out = Path(a.out)
    if a.check:
        with tempfile.TemporaryDirectory() as tmp:
            fresh = write_dataset(Path(tmp), a.seed)
        current = json.loads((out / "MANIFEST.json").read_text(encoding="utf-8"))
        same = fresh["files"] == current["files"] and fresh["dataset_hash"] == current["dataset_hash"]
        print(f"dataset hash (fresh)    {fresh['dataset_hash']}")
        print(f"dataset hash (on disk)  {current['dataset_hash']}")
        print("MATCH" if same else "MISMATCH")
        return 0 if same else 1
    m = write_dataset(out, a.seed)
    print(f"wrote {m['n_cases']} cases to {out} (seed {a.seed})")
    print(f"dataset hash {m['dataset_hash']}")
    for k, v in m["files"].items():
        print(f"  {v}  {k}")
    print(f"surface leakage AUC {m['surface_leakage_audit']['auc_overall']}")
    return 0


def cmd_validate(a: argparse.Namespace) -> int:
    from .dataset_generator import load_cases
    from .error_injection import validate_corruption

    n = 0
    for split in ("development", "evaluation"):
        for c in load_cases(Path(a.dataset) / split / f"{split}.jsonl"):
            validate_corruption(c.candidate, list(c.ground_truth.claims), c.label.candidate_is_correct)
            n += 1
    print(f"validated {n} cases: every corrupted candidate differs from ground truth, every correct one matches")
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


def cmd_estimate(a: argparse.Namespace) -> int:
    from .live_runner import estimate

    return estimate(a)


def cmd_list(a: argparse.Namespace) -> int:
    from .records import find_runs

    for d in find_runs(Path(a.root)):
        man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        print(f"{man['label']:9s} {man['run_id']}  {d}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="oversight-lab", description="Supermind Oversight Lab experiment runner")
    sub = p.add_subparsers(dest="command", required=True)
    g = sub.add_parser("generate-dataset", help="generate the synthetic pilot dataset")
    g.add_argument("--seed", type=int, default=20261201)
    g.add_argument("--out", default="datasets")
    g.add_argument("--check", action="store_true", help="regenerate in a temp dir and compare hashes")
    g.set_defaults(func=cmd_generate)
    v = sub.add_parser("validate-dataset", help="confirm corruption labels against ground truth")
    v.add_argument("--dataset", default="datasets")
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
    rp.add_argument("--run", required=True)
    rp.add_argument("--config", default="configs/experiment_001.json")
    rp.set_defaults(func=cmd_reproduce)
    ls = sub.add_parser("list-runs", help="list recorded runs")
    ls.add_argument("--root", default="results")
    ls.set_defaults(func=cmd_list)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
