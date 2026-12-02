"""Tests for the F5 planning calculations (PLANNING ONLY; nothing is frozen)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from oversight_lab import audit_planning as ap

ROOT = Path(__file__).resolve().parents[1]


def test_se0_closed_form() -> None:
    assert ap.se0(1600) == pytest.approx(0.014438, abs=1e-6)
    assert ap.half_width(1600, 1.0) == pytest.approx(0.02376, abs=1e-4)
    with pytest.raises(ValueError):
        ap.se0(1)


def test_p_pass_properties() -> None:
    assert ap.p_pass(0.5, 400, 1.0) == pytest.approx(0.0678, abs=1e-3)
    assert ap.p_pass(0.5, 10, 1.0) == 0.0
    assert ap.p_pass(0.52, 6000, 0.9) > ap.p_pass(0.53, 6000, 0.9) > ap.p_pass(0.54, 6000, 0.9)
    assert ap.p_pass(0.48, 6000, 0.9) == pytest.approx(ap.p_pass(0.52, 6000, 0.9))
    assert ap.p_joint(0.52, 6000, 0.9, 12) == pytest.approx(ap.p_pass(0.52, 6000, 0.9) ** 12)


def test_n_required_matches_plan() -> None:
    assert ap.n_required(0.52, 0.9, 0.9, k=12) == 5400
    assert ap.n_required(0.52, 0.9, 0.9, k=12, margin=0.08) == 1352
    n = ap.n_required(0.5, 1.0, 0.9)
    assert n is not None and ap.p_pass(0.5, n, 1.0) >= 0.9 > ap.p_pass(0.5, n - 8, 1.0)
    assert ap.n_required(0.56, 1.0, 0.9) is None


@pytest.mark.parametrize(
    ("ci90", "ci95", "expected"),
    [
        ((0.48, 0.52), (0.47, 0.53), "pass"),
        ((0.505, 0.53), (0.502, 0.535), "pass with detectable sub-margin signal"),
        ((0.532, 0.588), (0.527, 0.593), "fail"),
        ((0.47, 0.56), (0.46, 0.57), "inconclusive"),
        ((0.44, 0.49), (0.43, 0.495), "fail"),
    ],
)
def test_outcome_rule(ci90: tuple[float, float], ci95: tuple[float, float], expected: str) -> None:
    assert ap.outcome(ci90, ci95) == expected


def test_outcome_widened_margin_is_explicit() -> None:
    # A tight signal near AUC 0.55 fails at the proposed 0.05 margin but passes under the 0.08 widening.
    assert ap.outcome((0.535, 0.565), (0.532, 0.568)) == "fail"
    assert ap.outcome((0.535, 0.565), (0.532, 0.568), margin=0.08) == "pass with detectable sub-margin signal"
    # 90% CI of look-1 logic all_linear (95% CI illustrative) fails under both.
    assert ap.outcome((0.5319, 0.5878), (0.527, 0.593), margin=0.08) == "fail"


def test_audit_decision() -> None:
    p, s, f, i = "pass", "pass with detectable sub-margin signal", "fail", "inconclusive"
    assert ap.audit_decision([p, s], [i]) == "PASS"
    assert ap.audit_decision([p, f], []) == "FAIL"
    assert ap.audit_decision([p, i], []) == "NOT PASS (inconclusive)"
    assert ap.audit_decision([p, p], [f]) == "NOT PASS (inconclusive)"


def test_committed_planning_json_current_and_not_frozen() -> None:
    path = ROOT / "results" / "phase1_4" / "f5_planning.json"
    committed = json.loads(path.read_text(encoding="utf-8"))
    assert committed == json.loads(json.dumps(ap.planning_tables()))
    assert committed["status"] == "PROPOSED, NOT FROZEN, awaiting founder decision F5"
    assert math.isclose(committed["option_A_per_domain_12"]["theta=0.52"], 0.9451)
