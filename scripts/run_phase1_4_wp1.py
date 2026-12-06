"""Run the Phase 1.4 WP1 logic-leakage root-cause analyses (DEVELOPMENT / DESIGN DATA ONLY).

    python scripts/run_phase1_4_wp1.py            # write results/phase1_4/wp1_root_cause.json
    python scripts/run_phase1_4_wp1.py --check    # recompute and compare with the committed file

Never runs an acceptance look and never generates audit, annotation or acceptance seeds.
No network is used (outbound socket connections are disabled before any computation).

Research direction and proposed frameworks: Mariusz Swita. Copyright (c) 2026 Mariusz Swita.
"""

from __future__ import annotations

import argparse
import json
import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def _no_network(*_a: object, **_k: object) -> None:
    raise RuntimeError("network disabled for the WP1 analysis")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    socket.socket.connect = _no_network  # type: ignore[method-assign]
    socket.create_connection = _no_network  # type: ignore[assignment]
    from oversight_lab import logic_leakage_wp1 as w

    res = w.run()
    if args.check:
        old = json.loads(w.RESULT_PATH.read_text(encoding="utf-8"))
        same = w.comparable(old) == w.comparable(json.loads(json.dumps(res, sort_keys=True)))
        print("MATCH" if same else "MISMATCH")
        return 0 if same else 1
    w.write(res)
    print(f"wrote {w.RESULT_PATH} ({res['runtime_seconds_not_reproducible']} s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
