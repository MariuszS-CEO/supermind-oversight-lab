"""Run look 1 of the pre-registered leakage audit of generator 3.0.0 (Phase 1.3 step P3).

This script was run exactly once. A second run is refused by the look ledger
(``results/leakage_audit_v3/looks.json``): one look per generator version. ``--plan`` prints
what the look uses without generating or analysing any audit-seed data.

Research direction and proposed frameworks: Mariusz Swita. Copyright (c) 2026 Mariusz Swita.
"""

from __future__ import annotations

import argparse
import json
import socket
import sys
from typing import Any

from oversight_lab import dataset_v2, dataset_v3
from oversight_lab import leakage_audit_v3 as la
from oversight_lab.label_audit import DESIGN_SEEDS_TEST, DESIGN_SEEDS_TRAIN
from oversight_lab.spec_p13 import assigned, audit_look_seeds

LOOK = 1
GENERATOR_COMMIT = "f919ee9cc5f5a18e7edf390ccd897fd18be7f672"
POOL_SIZE = 8 * 200
CV_PERMUTATIONS = 200


def _no_network(*_a: Any, **_k: Any) -> None:
    raise RuntimeError("the leakage audit runs without network access")


def plan() -> dict[str, Any]:
    seeds = audit_look_seeds(LOOK)
    lo, hi = assigned("design_pool_training")
    return {
        "look": LOOK,
        "look_counter_before": la.look_counter(),
        "design_seeds": list(range(lo, hi + 1)),
        "audit_seeds": seeds,
        "confirmation": la.CONFIRM_PHRASE.format(look=LOOK, lo=seeds[0], hi=seeds[-1]),
        "generator": "dataset_v3.generate_cases_v3 (development composition, 200 cases per seed)",
        "v2_train_seeds": [*DESIGN_SEEDS_TRAIN, *DESIGN_SEEDS_TEST],
        "v2_test_seeds": list(DESIGN_SEEDS_TEST),
        "expected_pool_size": POOL_SIZE,
        "cv_permutations": CV_PERMUTATIONS,
        "generator_commit": GENERATOR_COMMIT,
        "ledger": str(la.LOOK_LEDGER),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--plan", action="store_true", help="print the look plan; generate nothing")
    ap.add_argument("--confirm", default="", help="the exact confirmation phrase")
    a = ap.parse_args(argv)
    p = plan()
    if a.plan:
        print(json.dumps(p, indent=2))
        return 0
    socket.socket.connect = _no_network  # type: ignore[method-assign]
    socket.create_connection = _no_network  # type: ignore[assignment]
    res = la.run_look(
        LOOK,
        a.confirm,
        generate=dataset_v3.generate_cases_v3,
        design_seeds=p["design_seeds"],
        v2_generate=dataset_v2.generate_cases,
        v2_train_seeds=p["v2_train_seeds"],
        v2_test_seeds=p["v2_test_seeds"],
        expected_pool_size=POOL_SIZE,
        cv_permutations=CV_PERMUTATIONS,
        generator_commit=GENERATOR_COMMIT,
        out_dir=la.LOOK_LEDGER.parent,
    )
    print(f"look {res['look']} complete: pooled_decision = {res['pooled_decision']}")
    print(json.dumps(res["pooled_decision_basis"], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
