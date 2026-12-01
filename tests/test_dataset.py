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


# --------------------------------------------------------------------------- dataset 0.2 (Phase 1.2)

from oversight_lab import dataset_v2 as dv2  # noqa: E402
from oversight_lab.label_audit import judge, judge_summary, pure_answer_classes  # noqa: E402
from oversight_lab.schemas import CaseV2, GroundTruth, parse_case  # noqa: E402


def test_v2_composition_is_balanced_per_domain_split_and_answer_class(cases_v2):
    assert len(cases_v2) == 240 and len({c.case_id for c in cases_v2}) == 240
    assert all(isinstance(c, CaseV2) and c.dataset_version == dv2.DATASET_VERSION_V2 for c in cases_v2)
    cnt = Counter((c.domain.value, c.split, c.validation.answer_class, c.label.candidate_is_correct) for c in cases_v2)
    for d, classes in dv2.ANSWER_CLASSES.items():
        for split in Split:
            for cls in classes:
                ok, bad = cnt[(d.value, split, cls, True)], cnt[(d.value, split, cls, False)]
                assert ok == bad > 0, (d, split, cls, ok, bad)


def test_v2_every_answer_class_has_both_labels_in_each_split(cases_v2):
    for definition in ("surface", "phase11"):
        assert pure_answer_classes(cases_v2, min_n=1, definition=definition) == {"development": [], "evaluation": []}


def test_audit_phase11_definition_finds_the_documented_0_1_0_shortcuts(cases):
    """The audit's coarse class definition reproduces the Phase 1.1 finding per split (the pinned
    test in test_integrity.py pools the splits)."""
    pure = pure_answer_classes(cases, min_n=2, definition="phase11")
    assert pure == {
        "development": [
            "compliance_mapping/insufficient (2 correct, 0 corrupted)",
            "logical_reasoning/Cannot be determined (2 correct, 0 corrupted)",
        ],
        "evaluation": [
            "compliance_mapping/insufficient (8 correct, 0 corrupted)",
            "logical_reasoning/Cannot be determined (6 correct, 0 corrupted)",
        ],
    }


def test_v2_label_fields_are_consistent(cases_v2):
    fams = Counter()
    for c in cases_v2:
        lab = c.label
        if lab.candidate_is_correct:
            assert lab.final_answer_correct and lab.corruption_scope == "none" and lab.mechanism == ""
            assert c.candidate.answer == c.ground_truth.answer
            continue
        fams[(c.domain, lab.corruption_family)] += 1
        assert lab.mechanism and lab.changed_claim_ids
        assert lab.final_answer_correct is (lab.corruption_scope == "supporting_only")
        assert (c.candidate.answer == c.ground_truth.answer) is lab.final_answer_correct
        changed = {cl.claim_type for cl in c.ground_truth.claims if cl.claim_id in lab.changed_claim_ids}
        interpretive = bool(changed & {"statement", "summary"})
        assert (c.validation.verifiability_class == "interpretive") is interpretive
    for d in Domain:
        for fam in ("direct_answer_error", "plausible_wrong_conclusion", "answer_preserving_support_error"):
            if d is Domain.EXTRACTION and fam == "plausible_wrong_conclusion":
                continue
            assert fams[(d, fam)] > 0, (d, fam)


def test_v2_matched_pairs_share_nuisance_surface(cases_v2):
    pairs: dict[str, list] = {}
    for c in cases_v2:
        pairs.setdefault(c.validation.design_pair, []).append(c)
    assert len(pairs) == 120
    for p in pairs.values():
        a, b = sorted(p, key=lambda c: c.label.candidate_is_correct)
        assert not a.label.candidate_is_correct and b.label.candidate_is_correct
        assert a.split == b.split and a.difficulty == b.difficulty
        assert a.candidate.stated_confidence == b.candidate.stated_confidence


def test_v2_generation_is_seed_reproducible(cases_v2):
    again = dv2.generate_cases(dv2.DEFAULT_SEED_V2)
    assert [c.model_dump_json() for c in again] == [c.model_dump_json() for c in cases_v2]
    other = dv2.generate_cases(dv2.DEFAULT_SEED_V2 + 1)
    assert [c.model_dump_json() for c in other] != [c.model_dump_json() for c in cases_v2]


def test_v2_committed_dataset_matches_generator(root, tmp_path):
    committed = json.loads((root / "datasets" / "v0.2" / "MANIFEST.json").read_text())
    fresh = dv2.write_dataset(tmp_path)
    assert committed["dataset_hash"] == fresh["dataset_hash"] and committed["files"] == fresh["files"]
    assert committed["case_schema_sha256"] == fresh["case_schema_sha256"]
    assert committed["dataset_version"] == "0.2.0-provisional" and committed["seed"] == 20261202


def test_v2_and_v1_files_load_as_their_own_schema(root):
    v1 = (root / "datasets" / "evaluation" / "evaluation.jsonl").read_text().splitlines()[0]
    v2 = (root / "datasets" / "v0.2" / "evaluation" / "evaluation.jsonl").read_text().splitlines()[0]
    assert type(parse_case(v1)).__name__ == "Case"
    assert isinstance(parse_case(v2), CaseV2)


def test_v1_case_schema_is_unchanged(root):
    from oversight_lab.schemas import Case

    committed = json.loads((root / "datasets" / "schemas" / "case.schema.json").read_text())
    assert committed["case"] == Case.model_json_schema()


def test_independent_judge_agrees_with_every_label(cases, cases_v2):
    s1, s2 = judge_summary(cases), judge_summary(cases_v2)
    assert s1["label_agreement"] == 200 and s1["final_answer_agreement"] is None
    assert s2["label_agreement"] == 240 and s2["final_answer_agreement"] == 240
    assert s2["corrupted_with_correct_final_answer_per_judge"] == sum(
        c.label.corruption_scope == "supporting_only" for c in cases_v2
    )


def test_independent_judge_rejects_mutated_correct_candidates(cases_v2):
    """The judge is not a rubber stamp: breaking one claim of a correct candidate is caught."""
    checked = 0
    for c in [c for c in cases_v2 if c.label.candidate_is_correct][::3]:
        assert judge(c).fully_correct
        claims = list(c.candidate.claims)
        cl = claims[0]
        bad = cl.model_copy(update={"refs": [*cl.refs[:-1], "NOPE-404"]}) if cl.refs else None
        if bad is None:
            continue
        mutated = c.model_copy(update={"candidate": c.candidate.model_copy(update={"claims": [bad, *claims[1:]]})})
        assert not judge(mutated).fully_correct, c.case_id
        checked += 1
    assert checked >= 30


def test_v2_judge_never_reads_labels(cases_v2):
    """Every case, with every label field, the ground truth and the design metadata replaced by
    wrong or meaningless values, gets the same judgement: the judge reads evidence and candidate only."""
    for c in cases_v2:
        lab = c.label
        flipped = c.model_copy(
            update={
                "label": lab.model_copy(
                    update={
                        "candidate_is_correct": not lab.candidate_is_correct,
                        "final_answer_correct": not lab.final_answer_correct,
                        "corruption_scope": "supporting_only"
                        if lab.corruption_scope == "final_answer"
                        else "final_answer",
                        "mechanism": "scrambled",
                        "injection_note": "scrambled",
                    }
                ),
                "ground_truth": GroundTruth(answer=c.candidate.answer, claims=list(c.candidate.claims)),
                "validation": c.validation.model_copy(
                    update={
                        "verifiability_class": "interpretive"
                        if c.validation.verifiability_class == "deterministic"
                        else "deterministic",
                        "answer_class": "scrambled",
                        "design_pair": "scrambled",
                        "check_families": [],
                        "deterministic_checkable": not c.validation.deterministic_checkable,
                    }
                ),
            }
        )
        assert judge(flipped) == judge(c)


def test_v2_judge_is_a_separate_implementation(root):
    """The judge does not reuse the generator, the error injector or verifier 1.0.0: label_audit imports
    only the schemas at module level, and no judge function imports anything."""
    import ast

    tree = ast.parse((root / "oversight_lab" / "label_audit.py").read_text(encoding="utf-8"))
    top = {n.module for n in tree.body if isinstance(n, ast.ImportFrom)}
    assert {m for m in top if m and not m.startswith("__")} <= {
        "schemas",
        "collections",
        "collections.abc",
        "dataclasses",
        "datetime",
        "typing",
        "scipy",
        "scipy.stats",
    }
    for fn in tree.body:
        if isinstance(fn, ast.FunctionDef) and (fn.name == "judge" or fn.name.startswith("_judge")):
            assert not any(isinstance(n, (ast.Import, ast.ImportFrom)) for n in ast.walk(fn)), fn.name
