"""Verifier 1.1.0 and the generated coverage matrix (Phase 1.3 step P2, W5).

Verifier 1.0.0 is unchanged (hash test). Property tests draw cases from generator 3.0.0 with
test-only seeds 41011-41013 and from the committed Dataset 0.2, plus randomly perturbed views.
"""

from __future__ import annotations

import hashlib
import json

import numpy as np
import pytest

from oversight_lab import coverage_matrix as cm
from oversight_lab import dataset_v3 as d3
from oversight_lab import verifier_v11 as v11
from oversight_lab.cli import main
from oversight_lab.independent_verifier import VERIFIER_VERSION, verify
from oversight_lab.schemas import Claim, Domain, EvidenceAccess, authorized_view

VERIFIER_1_0_0_SHA256 = "7a69f735850e7989a5f2e1b20c583a242c3e0be2e434426f08c47445c9632c08"
SEEDS = (41011, 41012, 41013)


@pytest.fixture(scope="module")
def views():
    out = []
    for s in SEEDS:
        for c in d3.generate_cases_v3(s, n_pairs=12):
            for acc in EvidenceAccess:
                out.append((c, authorized_view(c, acc)))
    return out


def test_verifier_1_0_0_is_byte_identical_to_phase_1_3_p1(root):
    data = (root / "oversight_lab" / "independent_verifier.py").read_bytes()
    assert hashlib.sha256(data).hexdigest() == VERIFIER_1_0_0_SHA256
    assert VERIFIER_VERSION == "1.0.0" and v11.VERIFIER_VERSION_V11 == "1.1.0"


def test_config_file_and_version_check(tmp_path):
    cfg = v11.load_config()
    assert cfg["outcomes"] == ["reject", "accept_verified", "accept_unverified", "abstain"]
    bad = tmp_path / "v.json"
    bad.write_text(json.dumps({"verifier_version": "1.0.0"}))
    with pytest.raises(ValueError, match=r"not a verifier 1\.1\.0"):
        v11.load_config(bad)


def test_same_checks_as_1_0_0_and_acceptance_split(views, cases_v2):
    pool = [(c, authorized_view(c, EvidenceAccess.PRIMARY_AND_INDEPENDENT)) for c in cases_v2] + views
    for _, v in pool:
        old, new = verify(v), v11.verify_v11(v)
        assert new.checks == old.checks and new.claims_checked == old.claims_checked
        if old.verdict == "accept":
            assert new.verdict in ("accept_verified", "accept_unverified") and new.counts_as_acceptance
        else:
            assert new.verdict == old.verdict and not new.counts_as_acceptance


def test_never_accept_verified_below_full_coverage_property(views, cases_v2):
    """Property: accept_verified implies every aspect class 1 and checked (coverage == 1)."""
    rng = np.random.default_rng(41014)
    pool = [v for _, v in views] + [authorized_view(c, EvidenceAccess.PRIMARY) for c in cases_v2]
    perturbed = []
    for v in pool:
        claims = list(v.candidate_claims)
        if claims and rng.random() < 0.5:
            k = int(rng.integers(0, len(claims)))
            claims[k] = claims[k].model_copy(update={"refs": [*claims[k].refs, "R1"] if rng.random() < 0.5 else []})
        if rng.random() < 0.3:
            claims.append(Claim(claim_id="cx", claim_type="summary", text="Overall the figures look fine."))
        perturbed.append(v.model_copy(update={"candidate_claims": claims}))
    seen = set()
    for v in pool + perturbed:
        r = v11.verify_v11(v)
        seen.add(r.verdict)
        if r.coverage < 1:
            assert r.verdict != "accept_verified"
        if r.is_verified:
            assert r.coverage == 1 and all(a.coverage_class == 1 for a in r.aspects)
    assert {"reject", "accept_verified", "accept_unverified"} <= seen


def test_abstain_and_unknown_domain(views):
    _, v = views[0]
    empty = v.model_copy(update={"candidate_claims": []})
    assert v11.verify_v11(empty).verdict == "abstain"
    blind = v.model_copy(update={"evidence": []})
    assert v11.view_domain(blind) is None
    r = v11.verify_v11(blind)
    assert all(a.coverage_class == 2 and not a.checked for a in r.aspects)
    assert r.verdict != "accept_verified"
    assert (
        v11.VerifierResultV11(verdict="abstain", checks=[], claims_total=0, claims_checked=0, aspects=[]).coverage == 0
    )


def test_interpretive_and_class_2_cases_are_never_verified(views):
    for c, v in views:
        r = v11.verify_v11(v)
        if c.validation.coverage_stratum in (2, 3):
            assert r.verdict in ("accept_unverified", "reject", "abstain")
            if not c.label.candidate_is_correct:
                assert r.verdict == "accept_unverified"  # 1.0.0 checks cannot see these mechanisms
        if c.domain is Domain.EXTRACTION or c.domain is Domain.LOGIC:
            assert r.verdict != "accept_verified"


def test_matrix_covers_every_generator_mechanism():
    rows = cm.build_matrix()
    mapped = {(r["domain"], r["mechanism"]) for r in rows}
    for d, mechs in cm.generator_mechanisms().items():
        for m in mechs:
            assert (d, m) in mapped
    assert {r["class"] for r in rows} == {1, 2, 3}


def test_unmapped_mechanism_fails(monkeypatch):
    real = cm.generator_mechanisms

    def extra() -> dict[str, set[str]]:
        out = real()
        out["math_reasoning"].add("brand_new_mechanism")
        return out

    monkeypatch.setattr(cm, "generator_mechanisms", extra)
    with pytest.raises(cm.UnmappedMechanism, match="brand_new_mechanism"):
        cm.build_matrix()


def test_missing_aspect_row_or_check_function_fails(monkeypatch):
    data = json.loads(cm.MAPPING_PATH.read_text(encoding="utf-8"))
    broken = json.loads(json.dumps(data))
    for r in broken["claim_aspects"]:
        if r["check_function"]:
            r["check_function"] = "_no_such_check"
    monkeypatch.setattr(cm, "mapping", lambda: broken)
    with pytest.raises(cm.UnmappedMechanism, match="does not exist"):
        cm.build_matrix()
    no_rows = {**data, "claim_aspects": []}
    monkeypatch.setattr(cm, "mapping", lambda: no_rows)
    with pytest.raises(cm.UnmappedMechanism, match="no claim-aspect row"):
        cm.build_matrix()


def test_generated_document_is_current(capsys):
    assert main(["coverage-matrix", "--check"]) == 0
    assert "MATCH" in capsys.readouterr().out
    assert cm.DOC_PATH.read_text(encoding="utf-8") == cm.matrix_document()


def test_coverage_matrix_command_writes_and_detects_drift(monkeypatch, tmp_path, capsys):
    target = tmp_path / "m.md"
    monkeypatch.setattr(cm, "DOC_PATH", target)
    assert main(["coverage-matrix", "--check"]) == 1
    assert main(["coverage-matrix"]) == 0
    assert main(["coverage-matrix", "--check"]) == 0
    assert "MISMATCH" in capsys.readouterr().out


def test_v02_counts_match_the_frozen_spec_observation():
    rows = cm.v02_verdicts_v11()
    accepted_corrupted = sum(r["n"] for r in rows if r["label"] == "corrupted" and r["verdict_1_0_0"] == "accept")
    assert accepted_corrupted == 24  # spec section 5.1: 11 logic + 1 compliance + 12 extraction
    verified = {r["domain"] for r in rows if r["verdict_1_1_0"] == "accept_verified"}
    assert verified == {"math_reasoning"}


def test_claim_coverage_and_aspect_class_defaults():
    c = Claim(claim_id="c1", claim_type="numeric", text="x", value="1", refs=["T1"])
    assert cm.claim_aspects(c) == ["value", "refs_exist", "refs_support"]
    assert cm.claim_coverage("math_reasoning", [c])[0]["aspects"] == {"value": 1, "refs_exist": 1, "refs_support": 1}
    assert cm.aspect_class("math_reasoning", "verdict", "value") == 2
    with pytest.raises(cm.UnmappedMechanism):
        cm.mechanism_class("math_reasoning", "nope")
