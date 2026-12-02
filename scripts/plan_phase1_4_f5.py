"""Write results/phase1_4/f5_planning.json (PLANNING ONLY; PROPOSED, NOT FROZEN, awaiting founder decision F5).

Research direction and proposed frameworks: Mariusz Swita. Copyright (c) 2026 Mariusz Swita.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "results" / "phase1_4" / "f5_planning.json"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    from oversight_lab.audit_planning import planning_tables

    text = json.dumps(planning_tables(), indent=1, sort_keys=True) + "\n"
    if args.check:
        same = OUT.read_text(encoding="utf-8") == text
        print("MATCH" if same else "MISMATCH")
        return 0 if same else 1
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
