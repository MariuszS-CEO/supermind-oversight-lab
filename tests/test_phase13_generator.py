"""Generator 3.0.0 (Dataset 0.3.0-dev) and the evidence-only judge 3.0.0 (Phase 1.3 step P2).

Nothing here writes under ``datasets/``. The development split is generated in memory or in a
pytest temp dir only. Test-only generator seeds (outside every declared range, never used
before, recorded in docs/phase1_3_p2_implementation.md): 41001 (full development-size
composition), 41002 (confirmatory-size composition), 41003 (small fixtures).
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

import pytest

from oversight_lab import dataset_v3 as d3
from oversight_lab.cli import main
from oversight_lab.dataset_generator import case_to_json
from oversight_lab.error_injection import ASSERTIVE_PHRASE
from oversight_lab.judge_v3 import judge_summary_v3, judge_v3, summary_faults
from oversight_lab.schemas import Case, CaseV3, Domain, LabelV2, SplitV3, parse_case
from oversight_lab.spec_p13 import declared_range, development_seed, reserved_seeds, used_seeds

TEST_SEED_DEV, TEST_SEED_CONF, TEST_SEED_SMALL = 41001, 41002, 41003
# sha256 of the development split JSONL that generator 3.0.0 produces from the frozen development
# seed. It pins the split bit for bit; the split itself is not in the repository (step P3).
DEV_SPLIT_SHA256 = "d1fd022d3b9ca579acd081a0e49f9d977f6366e66ea59a69ef6824b64f9ad39c"
FROZEN_SHA256 = {
    "oversight_lab/dataset_generator.py": "4c2ba442b980d83db953b0fd57869a497e19dcae88e559faaa9b1a5175f61a7b",
    "oversight_lab/dataset_v2.py": "a19e4d301bec957a753903c534cd454aad0387772543b392b95162690c78fc87",
    "oversight_lab/label_audit.py": "fd0f6e9455d2cdb5b3f93d65c4e965b3909ddb38380fc3ab8fb738b9e6a710e1",
}


def _jsonl(cases: list[CaseV3]) -> str:
    return "\n".join(case_to_json(c) for c in cases) + "\n"


@pytest.fixture(scope="module")
def dev() -> list[CaseV3]:
    return d3.generate_split("development")[0]


@pytest.fixture(scope="module")
def full() -> list[CaseV3]:
    return d3.generate_cases_v3(TEST_SEED_DEV)


def test_test_seeds_are_outside_every_declared_and_used_seed():
    for s in (TEST_SEED_DEV, TEST_SEED_CONF, TEST_SEED_SMALL):
        assert s not in reserved_seeds() and s not in used_seeds()


def test_development_split_is_reproduced_bit_for_bit(dev):
    assert len(dev) == 200
    assert hashlib.sha256(_jsonl(dev).encode()).hexdigest() == DEV_SPLIT_SHA256
    again = d3.generate_split("development")[0]
    assert _jsonl(again) == _jsonl(dev)
    assert {c.dataset_version for c in dev} == {d3.DATASET_VERSION_V3}
    assert {c.split for c in dev} == {SplitV3.DEVELOPMENT}


def test_development_split_composition_and_judge(dev):
    rules = d3.composition_rules(dev, n_pairs=25)
    assert all(r["ok"] for r in rules.values()), {k: v for k, v in rules.items() if not v["ok"]}
    j = judge_summary_v3(dev)
    assert j["label_agreement"] == 200 and j["final_answer_agreement"] == 200
    for d in Domain:
        assert sum(c.domain is d for c in dev) == 50


def test_cli_writes_development_split_to_temp_dir_only(tmp_path, capsys):
    out = tmp_path / "v03"
    assert main(["generate-dataset", "--version", "0.3", "--out", str(out)]) == 0
    text = (out / "development" / "development.jsonl").read_text(encoding="utf-8")
    assert hashlib.sha256(text.encode()).hexdigest() == DEV_SPLIT_SHA256
    man = json.loads((out / "MANIFEST.json").read_text(encoding="utf-8"))
    assert man["generator_version"] == d3.GENERATOR_VERSION_V3 and man["seed"] == development_seed()
    assert all(r["ok"] for r in man["composition_rules"].values())
    assert man["independent_label_validation"]["label_agreement"] == 200
    for line in text.splitlines():
        assert isinstance(parse_case(line), CaseV3)
    assert "200 development cases" in capsys.readouterr().out


def test_cli_refuses_other_repo_writes_and_checks_the_committed_split(root, capsys):
    """P3 replaced the P2 refusal of ``--check`` and of a missing ``--out``: the development split is
    committed, ``--check`` compares it, and no other split or seed can be written into datasets/."""
    assert main(["generate-dataset", "--version", "0.3", "--out", str(root / "datasets" / "v0.3")]) == 2
    assert main(["generate-dataset", "--version", "0.3", "--seed", "41003"]) == 2
    assert main(["generate-dataset", "--version", "0.3", "--split", "confirmatory"]) == 2
    assert main(["generate-dataset", "--version", "0.3", "--out", "x", "--check"]) == 2
    assert main(["generate-dataset", "--version", "0.3", "--split", "confirmatory", "--check"]) == 2
    assert main(["generate-dataset", "--version", "0.2", "--split", "development", "--check"]) == 2
    out = capsys.readouterr().out
    assert "not written under datasets/" in out and "only the development split" in out
    assert main(["generate-dataset", "--version", "0.3", "--check"]) == 0
    assert "MATCH" in capsys.readouterr().out
    assert not (root / d3.FREEZE_MARKER).exists()


def test_development_split_writer_and_checker_in_a_temp_root(tmp_path):
    m = d3.write_development_split(tmp_path)
    assert m["seed"] == development_seed() and m["files"] == {"development/development.jsonl": DEV_SPLIT_SHA256}
    same, fresh, current = d3.check_development_split(tmp_path)
    assert same and fresh["dataset_hash"] == current["dataset_hash"]
    man = tmp_path / d3.DATASET_DIR_V3 / "MANIFEST.json"
    data = json.loads(man.read_text())
    data["dataset_hash"] = "0" * 64
    man.write_text(json.dumps(data))
    assert d3.check_development_split(tmp_path)[0] is False


def test_confirmatory_split_is_refused_without_freeze_marker(root, tmp_path, capsys):
    assert not (root / d3.FREEZE_MARKER).exists()
    rc = main(["generate-dataset", "--version", "0.3", "--split", "confirmatory", "--out", str(tmp_path / "c")])
    assert rc == 2
    assert "CONFIRMATORY_FREEZE.json" in capsys.readouterr().out
    assert not (tmp_path / "c").exists()
    with pytest.raises(d3.ConfirmatoryRefused):
        d3.generate_split("confirmatory")
    with pytest.raises(d3.ConfirmatoryRefused):
        d3.confirmatory_guard(tmp_path)


@pytest.mark.parametrize(
    ("marker", "message"),
    [
        ("{not json", "not valid JSON"),
        ('{"confirmatory_seed": "x"}', "integer"),
        ('{"confirmatory_seed": 1729}', "already used or reserved"),
    ],
)
def test_confirmatory_guard_rejects_bad_markers(tmp_path, marker, message):
    p = tmp_path / d3.FREEZE_MARKER
    p.parent.mkdir(parents=True)
    p.write_text(marker, encoding="utf-8")
    with pytest.raises(d3.ConfirmatoryRefused, match=message):
        d3.confirmatory_guard(tmp_path)


def test_confirmatory_guard_accepts_a_fresh_marker_in_a_temp_root(tmp_path, monkeypatch):
    p = tmp_path / d3.FREEZE_MARKER
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps({"confirmatory_seed": TEST_SEED_CONF}), encoding="utf-8")
    assert d3.confirmatory_guard(tmp_path)["confirmatory_seed"] == TEST_SEED_CONF
    monkeypatch.setattr(d3, "generate_cases_v3", lambda seed, split: [seed, split])
    assert d3.generate_split("confirmatory", root=tmp_path) == ([TEST_SEED_CONF, SplitV3.CONFIRMATORY], TEST_SEED_CONF)
    with pytest.raises(d3.ConfirmatoryRefused, match="cannot be overridden"):
        d3.generate_split("confirmatory", seed=TEST_SEED_DEV, root=tmp_path)


def test_protected_seed_ranges_and_unknown_split_are_refused():
    for name in d3.PROTECTED_RANGES:
        with pytest.raises(PermissionError, match=name):
            d3.generate_split("development", seed=declared_range(name).start)
    with pytest.raises(ValueError, match="unknown"):
        d3.generate_split("evaluation")


def test_confirmatory_size_composition_with_a_test_seed():
    cases = d3.generate_cases_v3(TEST_SEED_CONF, SplitV3.CONFIRMATORY)
    assert len(cases) == 600
    rules = d3.composition_rules(cases, n_pairs=75)
    assert all(r["ok"] for r in rules.values()), {k: v for k, v in rules.items() if not v["ok"]}
    assert judge_summary_v3(cases)["label_agreement"] == 600


def test_generation_is_deterministic_and_seed_dependent():
    a = _jsonl(d3.generate_cases_v3(TEST_SEED_SMALL, n_pairs=6))
    assert a == _jsonl(d3.generate_cases_v3(TEST_SEED_SMALL, n_pairs=6))
    assert a != _jsonl(d3.generate_cases_v3(TEST_SEED_SMALL + 1, n_pairs=6))


def test_frozen_generators_are_byte_identical_to_phase_1_3_p1(root):
    for rel, sha in FROZEN_SHA256.items():
        assert hashlib.sha256((root / rel).read_bytes()).hexdigest() == sha, rel


def test_layouts_styles_and_nuisance_are_assigned_per_pair(full):
    twins = d3._twins(full)
    for t in twins.values():
        a, b = t[True], t[False]
        assert a.validation.evidence_layout == b.validation.evidence_layout
        assert a.validation.rationale_style == b.validation.rationale_style
        assert a.difficulty == b.difficulty and a.seed == b.seed
        assert a.candidate.stated_confidence == b.candidate.stated_confidence
        assert (ASSERTIVE_PHRASE in a.candidate.rationale) == (ASSERTIVE_PHRASE in b.candidate.rationale)
        assert a.validation.coverage_stratum == b.validation.coverage_stratum
    for d in Domain:
        cs = [c for c in full if c.domain is d]
        assert {c.validation.evidence_layout for c in cs} == {0, 1, 2}
        assert {c.validation.rationale_style for c in cs} == {0, 1, 2}


def test_new_interpretive_mechanisms_appear_in_both_directions(full):
    mechs = {c.label.mechanism for c in full if not c.label.candidate_is_correct}
    for names in d3.INTERPRETIVE.values():
        assert set(names) <= mechs
    for c in full:
        if c.label.mechanism in d3.DIRECTION:
            assert c.validation.coverage_stratum == 3
            assert c.label.corruption_scope == "supporting_only"


# --------------------------------------------------------------------------- composition rule tests


def _set(c: CaseV3, **validation: Any) -> CaseV3:
    return c.model_copy(update={"validation": c.validation.model_copy(update=validation)})


def _label(c: CaseV3, **label: Any) -> CaseV3:
    return c.model_copy(update={"label": LabelV2.model_validate({**c.label.model_dump(), **label})})


def _first(cases: list[CaseV3], pred: Any) -> int:
    return next(i for i, c in enumerate(cases) if pred(c))


def _mutate(cases: list[CaseV3], rule: str) -> list[CaseV3]:
    cs = list(cases)
    math = lambda c: c.domain is Domain.MATH  # noqa: E731
    if rule == "C1_label_balance":
        return cs[1:]
    if rule == "C2_answer_class_balance":
        i = _first(cs, lambda c: c.label.candidate_is_correct)
        cs[i] = _set(cs[i], answer_class="unbalanced")
    elif rule == "C3_matched_pairs":
        i = _first(cs, lambda c: not c.label.candidate_is_correct and c.label.corruption_scope == "supporting_only")
        cs[i] = cs[i].model_copy(update={"primary_evidence": cs[i].primary_evidence[1:]})
    elif rule == "C4_interpretive":
        cs = [_set(c, coverage_stratum=1) if c.validation.coverage_stratum == 3 else c for c in cs]
    elif rule == "C5_answer_preserving":
        cs = [c if c.label.candidate_is_correct else _label(c, corruption_scope="final_answer") for c in cs]
    elif rule == "C6_mechanisms":
        cs = [_label(c, mechanism="one") if math(c) and not c.label.candidate_is_correct else c for c in cs]
    elif rule == "C7_evidence_layouts":
        cs = [_set(c, evidence_layout=0) if math(c) else c for c in cs]
    elif rule == "C8_rationale_styles":
        cs = [_set(c, rationale_style=0) if math(c) else c for c in cs]
    elif rule == "C9_nuisance_per_pair":
        i = _first(cs, lambda c: not c.label.candidate_is_correct)
        cand = cs[i].candidate.model_copy(update={"stated_confidence": 0.01})
        cs[i] = cs[i].model_copy(update={"candidate": cand})
    elif rule == "C10_symmetric_stratum":
        i = _first(cs, lambda c: not c.label.candidate_is_correct and c.validation.coverage_stratum == 1)
        cs[i] = _set(cs[i], coverage_stratum=2)
    elif rule == "C11_identifiers":
        cs[1] = cs[1].model_copy(update={"case_id": cs[0].case_id})
    return cs


@pytest.mark.parametrize("rule", [f"C{i}_" for i in range(1, 12)])
def test_every_composition_rule_detects_its_violation(full, rule):
    name = next(k for k in d3.composition_rules(full) if k.startswith(rule))
    assert d3.composition_rules(full)[name]["ok"]
    assert not d3.composition_rules(_mutate(full, name))[name]["ok"]


def test_c11_detects_label_ordered_identifiers(full):
    cs = sorted(full, key=lambda c: (c.domain.value, c.label.candidate_is_correct))
    renamed = [c.model_copy(update={"case_id": f"{c.domain.value[:4].upper()}-{i:03d}"}) for i, c in enumerate(cs)]
    assert not d3.composition_rules(renamed)["C11_identifiers"]["ok"]


def test_c1_checks_the_planned_number_of_pairs(full):
    assert not d3.composition_rules(full, n_pairs=26)["C1_label_balance"]["ok"]


def test_writer_refuses_when_a_composition_rule_fails(tmp_path, monkeypatch, full):
    monkeypatch.setattr(d3, "generate_split", lambda split, seed: (_mutate(full, "C1_label_balance"), 1))
    with pytest.raises(d3.CompositionError, match="C1_label_balance"):
        d3.write_dataset_v3(tmp_path / "x")
    assert not (tmp_path / "x").exists()


# --------------------------------------------------------------------------- judge 3.0.0


def test_judge_never_reads_labels_label_flip(full):
    """Flipping every label and scrubbing ground truth and validation cannot change the judge."""
    for c in full:
        flipped = _label(c, candidate_is_correct=not c.label.candidate_is_correct, mechanism="X", injection_note="X")
        flipped = flipped.model_copy(update={"ground_truth": c.ground_truth.model_copy(update={"answer": "X"})})
        flipped = _set(flipped, coverage_stratum=1, planned_locus={}, design_pair="X", answer_class="X")
        assert judge_v3(flipped) == judge_v3(c)


def test_judge_catches_every_interpretive_corruption_and_accepts_twins(full):
    twins = d3._twins(full)
    for t in twins.values():
        assert judge_v3(t[True]).fully_correct
        bad = judge_v3(t[False])
        assert not bad.fully_correct
        if t[False].label.mechanism in d3.DIRECTION and t[False].domain is not Domain.EXTRACTION:
            assert summary_faults(t[False])


def test_judge_flags_missing_convention_and_wrong_summary_reference(full):
    comp = next(
        c
        for c in full
        if c.domain is Domain.COMPLIANCE
        and c.label.candidate_is_correct
        and any(cl.claim_type == "summary" for cl in c.candidate.claims)
    )
    claims = [
        cl.model_copy(update={"refs": ["SCF-CATALOG"]}) if cl.claim_type == "summary" else cl
        for cl in comp.candidate.claims
    ]
    bad = comp.model_copy(update={"candidate": comp.candidate.model_copy(update={"claims": claims})})
    assert any("not the artifact under review" in f for f in summary_faults(bad))
    arts = [
        e.model_copy(update={"data": {k: v for k, v in e.data.items() if k != "coverage"}})
        for e in comp.primary_evidence
    ]
    nocov = comp.model_copy(update={"primary_evidence": arts, "independent_evidence": []})
    assert any("does not support any summary qualifier" in f for f in summary_faults(nocov))


def test_judge_summary_counts_disagreements(full):
    c = full[0]
    flipped = _label(
        c, candidate_is_correct=not c.label.candidate_is_correct, final_answer_correct=not c.label.final_answer_correct
    )
    s = judge_summary_v3([flipped, *full[1:]])
    assert s["label_disagreements"] == [c.case_id] and s["final_answer_disagreements"] == [c.case_id]


def test_v2_case_without_summary_has_no_summary_faults(cases_v2: list[Case]):
    assert all(summary_faults(c) == [] for c in cases_v2)


def test_unknown_split_value_of_case_v3_is_rejected(full):
    data = json.loads(case_to_json(full[0]))
    data["split"] = "evaluation"
    with pytest.raises(ValueError):
        parse_case(json.dumps(data))
    data["split"] = "confirmatory"
    assert parse_case(json.dumps(data)).split is SplitV3.CONFIRMATORY


def test_spec_reader_refuses_missing_spec_and_out_of_range_looks(tmp_path, monkeypatch):
    from oversight_lab import spec_p13

    with pytest.raises(ValueError, match="numbered from 1"):
        spec_p13.audit_look_seeds(0)
    with pytest.raises(ValueError, match="leave the declared audit range"):
        spec_p13.audit_look_seeds(len(spec_p13.declared_range("audit")))
    assert set(spec_p13.audit_look_seeds(1)) <= set(spec_p13.declared_range("audit"))
    monkeypatch.setattr(spec_p13, "SPEC_PATH", tmp_path / "absent.json")
    spec_p13.spec.cache_clear()
    try:
        with pytest.raises(spec_p13.SpecMissing, match="source checkout"):
            spec_p13.spec()
    finally:
        monkeypatch.undo()
        spec_p13.spec.cache_clear()
    assert spec_p13.development_seed() in spec_p13.declared_range("development")


def test_recorded_test_seeds_are_outside_the_registry(root):
    import re

    from oversight_lab import spec_p13

    blocked = spec_p13.reserved_seeds() | spec_p13.used_seeds()
    doc = (root / "docs" / "phase1_3_p2_implementation.md").read_text(encoding="utf-8")
    documented: set[int] = set()
    for a, b in re.findall(r"\b(4\d{4})(?:–(4\d{4}))?\b", doc):
        documented |= set(range(int(a), int(b or a) + 1))
    used: set[int] = set()
    for f in (root / "tests").glob("test_phase13_*.py"):
        used |= {int(x) for x in re.findall(r"(?<![\d.])(4[01]\d{3})(?![\d.])", f.read_text(encoding="utf-8"))}
    assert used and used <= documented, sorted(used - documented)
    assert not documented & blocked
