"""Tests for the Phase 1.4 WP1 logic-leakage root-cause module (development / design data only)."""

from __future__ import annotations

import json

import numpy as np
import pytest

from oversight_lab import logic_leakage_wp1 as w
from oversight_lab.schemas import Domain


@pytest.fixture(scope="module")
def design_logic() -> list:
    pools = w.generate_v3(w.POOL_D[:2])
    return [c for _, cs in pools for c in cs if c.domain is Domain.LOGIC]


@pytest.mark.parametrize("seed", [320001, 320999, 330001, 330999, 339999, 340001, 340999])
def test_protected_seeds_refused(seed: int) -> None:
    with pytest.raises(w.SeedRefused):
        w.check_seed(seed, "3.0.0")
    with pytest.raises(w.SeedRefused):
        w.generate_v3([seed])


@pytest.mark.parametrize("seed", [1, 310999, 400001, 410001, 404999, 406000])
def test_unallocated_seeds_refused(seed: int) -> None:
    with pytest.raises(w.SeedRefused):
        w.check_seed(seed, "3.0.0")


def test_allocated_seeds_allowed() -> None:
    for s in (*w.POOL_D, *w.POOL_T, *w.POOL_B, w.DEV_SEED):
        w.check_seed(s, "3.0.0")
    for s in w.POOL_V2:
        w.check_seed(s, "2.0.0")
    with pytest.raises(w.SeedRefused):
        w.check_seed(w.POOL_V2[0], "3.0.0")


def test_preregistration_hash_pinned(tmp_path) -> None:
    assert w.check_preregistration() == w.PREREG_SHA256
    bad = tmp_path / "p.md"
    bad.write_bytes(w.PREREG_PATH.read_bytes() + b"\n")
    with pytest.raises(RuntimeError):
        w.check_preregistration(bad)


def test_every_logic_rationale_parses(design_logic: list) -> None:
    for c in design_logic:
        p = w.parse_logic(c.candidate.rationale)
        assert p["unparsed"] == []
        assert p["verdict"] in {"true", "false", "undetermined"}
        assert p["steps"]


def test_no_correct_case_is_l_flagged(design_logic: list) -> None:
    for c in design_logic:
        if w.labels([c])[0] == 0:
            assert w.legit_flags(c.candidate.rationale)["L_any"] == 0


def test_l_flags_only_on_expected_mechanisms(design_logic: list) -> None:
    allowed = {"deny_antecedent", "affirm_consequent", "invalid_derivation"}
    flagged = {w._mech(c) for c in design_logic if w.legit_flags(c.candidate.rationale)["L_any"]}
    assert flagged <= allowed


def test_flag_logic_on_synthetic_text() -> None:
    ok = "By R1, since a b, c d. By R2, since c d, e f. Therefore e f."
    assert w.legit_flags(ok)["L_any"] == 0
    broken = "By R1, since a b, c d. By R2, since x y, e f. Therefore e f."
    assert w.legit_flags(broken)["L1_chain_break"] == 1
    mismatch = "By R1, since a b, c d. Therefore e f."
    assert w.legit_flags(mismatch)["L2_verdict_mismatch"] == 1


def test_holm_monotone() -> None:
    adj = w.holm({"a": 0.01, "b": 0.04, "c": 0.03})
    assert adj["a"] == pytest.approx(0.03)
    assert adj["c"] == pytest.approx(0.06)
    assert adj["b"] == pytest.approx(0.06)
    assert all(0 <= v <= 1 for v in adj.values())


def test_small_run_deterministic_and_labelled() -> None:
    a = w.comparable(w.run(reps=30, small=True))
    b = w.comparable(w.run(reps=30, small=True))
    assert a == b
    assert a["label"] == w.LABEL
    assert "DEVELOPMENT" in a["label"]
    assert np.isfinite(a["attribution"]["all_linear"]["all_logic_pairs"]["roc_auc"])


def test_committed_results_labelled_development() -> None:
    res = json.loads(w.RESULT_PATH.read_text(encoding="utf-8"))
    assert "DEVELOPMENT" in res["label"]
    assert res["preregistration_sha256"] == w.PREREG_SHA256
    for pool in res["pools"].values():
        lo, hi = pool["seeds"]
        assert hi < 320000 or lo > 340999
