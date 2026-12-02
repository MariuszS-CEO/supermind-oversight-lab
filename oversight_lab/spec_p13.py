"""Read-only access to the frozen Phase 1.3 P1 specification (``docs/specs/phase1_3_p1_spec.json``).

Seeds, seed ranges, composition minimums and leakage margins are taken from the frozen,
machine-readable specification instead of being copied into code, so that the code cannot
silently drift from the specification and the specification stays the single source of
truth. The file is never written by this package.

Research direction and proposed frameworks: Mariusz Swita. Copyright (c) 2026 Mariusz Swita.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = REPO_ROOT / "docs" / "specs" / "phase1_3_p1_spec.json"


class SpecMissing(RuntimeError):
    """The frozen specification file is not available (for example in an installed wheel)."""


@lru_cache(maxsize=1)
def spec() -> dict[str, Any]:
    if not SPEC_PATH.exists():
        raise SpecMissing(f"frozen Phase 1.3 specification not found at {SPEC_PATH}; use a source checkout")
    data: dict[str, Any] = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    return data


def _range(pair: list[int]) -> range:
    return range(int(pair[0]), int(pair[1]) + 1)


def development_seed() -> int:
    return int(spec()["dataset_0_3"]["development_seed"])


def declared_range(name: str) -> range:
    """A declared seed range by its specification name (``design``, ``audit``, ...)."""
    return _range(spec()["seed_registry"]["declared"][name])


def assigned(name: str) -> Any:
    return spec()["seed_registry"]["assigned"][name]


def used_seeds() -> set[int]:
    out: set[int] = set()
    for v in spec()["seed_registry"]["used"].values():
        if isinstance(v, list):
            out |= set(_range(v))
    return out


def reserved_seeds() -> set[int]:
    """Every seed the specification declares for a purpose (development, design, audit, ...)."""
    out: set[int] = set()
    for v in spec()["seed_registry"]["declared"].values():
        out |= set(_range(v))
    return out


def audit_look_seeds(look: int) -> list[int]:
    """Seeds of audit look ``look`` (1-based), per the frozen rule.

    Seed = (first audit seed - 1) + 10 (k - 1) + j, j = 1..8.
    """
    if look < 1:
        raise ValueError("audit looks are numbered from 1")
    base = declared_range("audit").start - 1
    seeds = [base + 10 * (look - 1) + j for j in range(1, 9)]
    if seeds[-1] not in declared_range("audit"):
        raise ValueError(f"audit look {look} would leave the declared audit range")
    return seeds


def composition_minimums() -> dict[str, Any]:
    return dict(spec()["dataset_0_3"]["composition_minimums"])


def split_design(split: str) -> dict[str, Any]:
    return dict(spec()["dataset_0_3"]["splits"][split])


def leakage_rules() -> dict[str, Any]:
    return dict(spec()["leakage_audit"])
