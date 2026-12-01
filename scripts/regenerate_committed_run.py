#!/usr/bin/env python
"""Maintainer tool: regenerate the committed mock run in place, keeping its run id.

The pipeline refuses to write into a completed run (overwrite protection). When a code
change legitimately alters the recorded artifacts (Phase 1.1: decimal rounding of
``p_correct``), this script re-executes the experiment into a temporary directory under the
same run id and then replaces the committed files. It is a deliberate, visible maintainer
action and is recorded in CHANGELOG.md; it is not used by tests or CI.

    python scripts/regenerate_committed_run.py
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from oversight_lab.experiment import run_experiment  # noqa: E402
from oversight_lab.records import DETERMINISTIC_ARTIFACTS, find_runs, load_run  # noqa: E402
from oversight_lab.reporting import make_figures, markdown_report  # noqa: E402


def main() -> int:
    target = next(r for r in find_runs(ROOT / "results") if r.parent.name == "mock")
    with tempfile.TemporaryDirectory() as tmp:
        fresh = run_experiment(ROOT / "configs" / "experiment_001.json", Path(tmp), base=ROOT, run_id=target.name)
        run = load_run(fresh)
        (fresh / "report.md").write_text(markdown_report(run), encoding="utf-8")
        for name in (*DETERMINISTIC_ARTIFACTS, "manifest.json", "report.md"):
            shutil.copyfile(fresh / name, target / name)
        for p in make_figures(load_run(target), ROOT / "figures"):
            print(f"figure {p.relative_to(ROOT)}")
    for k, v in load_run(target)["manifest"]["content_hashes"].items():
        print(f"  {v}  {k}")
    print(f"regenerated {target.relative_to(ROOT)} (SIMULATED)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
