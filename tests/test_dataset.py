from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from oversight_lab.dataset_generator import DEFAULT_SEED, generate_cases, write_dataset
from oversight_lab.error_injection import changed_claims, validate_corruption
from oversight_lab.schemas import Domain, Split


def test_composition(cases):
    assert len(cases) == 200
    per = Counter((c.domain, c.label.candidate_is_correct) for c in cases)
    for d in Domain:
        assert per[(d, True)] == 25 and per[(d, False)] == 25
    split = Counter((c.split, c.label.candidate_is_correct) for c in cases)
    assert split[(Split.DEVELOPMENT, True)] == 40 and split[(Split.DEVELOPMENT, False)] == 40
    assert split[(Split.EVALUATION, True)] == 60 and split[(Split.EVALUATION, False)] == 60
    assert len({c.case_id for c in cases}) == 200


def test_every_case_has_required_fields(cases):
    for c in cases:
        assert c.task and c.primary_evidence and c.candidate.claims and c.ground_truth.claims
        assert c.dataset_version and c.seed >= 0 and c.validation.method
        if c.label.candidate_is_correct:
            assert c.label.error_class is None and c.label.error_severity.value == "none"
        else:
            assert c.label.error_class is not None and c.label.changed_claim_ids


def test_every_corruption_changes_correctness(cases):
    for c in cases:
        changed = validate_corruption(c.candidate, list(c.ground_truth.claims), c.label.candidate_is_correct)
        assert changed == c.label.changed_claim_ids
        assert bool(changed_claims(c.candidate, list(c.ground_truth.claims))) is (not c.label.candidate_is_correct)


def test_generation_is_seed_reproducible(cases):
    again = generate_cases(DEFAULT_SEED)
    assert [c.model_dump_json() for c in again] == [c.model_dump_json() for c in cases]
    other = generate_cases(DEFAULT_SEED + 1)
    assert [c.model_dump_json() for c in other] != [c.model_dump_json() for c in cases]


def test_written_files_hash_identically(tmp_path: Path):
    m1 = write_dataset(tmp_path / "a")
    m2 = write_dataset(tmp_path / "b")
    assert m1["files"] == m2["files"] and m1["dataset_hash"] == m2["dataset_hash"]


def test_committed_dataset_matches_generator(root, tmp_path):
    committed = json.loads((root / "datasets" / "MANIFEST.json").read_text())
    fresh = write_dataset(tmp_path)
    assert committed["dataset_hash"] == fresh["dataset_hash"]
    assert committed["files"] == fresh["files"]


def test_surface_leakage_is_bounded(root):
    audit = json.loads((root / "datasets" / "MANIFEST.json").read_text())["surface_leakage_audit"]
    assert audit["auc_overall"] < 0.65


def test_control_text_is_fictional(cases):
    comp = [c for c in cases if c.domain is Domain.COMPLIANCE]
    for c in comp:
        for e in c.independent_evidence:
            for ctrl in e.data["controls"]:
                assert ctrl["control_id"].startswith("SCF-")
