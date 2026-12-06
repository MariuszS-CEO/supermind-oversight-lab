"""Consistency checks for the Phase 1.3 P1 specifications (docs/specs).

The specifications were written before any Dataset 0.3 data existed. These tests check that the
machine-readable part agrees with itself, that the seeds it declares are used only where the
specification assigns them (step P3: the development split manifest and the look-1 audit
provenance, each a scoped exemption), and that nothing the specifications forbid (the
confirmatory split, a confirmatory freeze marker) exists.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any

import pytest

from oversight_lab.dataset_generator import DEFAULT_SEED
from oversight_lab.dataset_v2 import DEFAULT_SEED_V2
from oversight_lab.label_audit import DESIGN_SEEDS_TEST, DESIGN_SEEDS_TRAIN

ROOT = Path(__file__).resolve().parent.parent
DEV_SPLIT_SHA256 = "d1fd022d3b9ca579acd081a0e49f9d977f6366e66ea59a69ef6824b64f9ad39c"
SPECS = ROOT / "docs" / "specs"
SPEC_FILES = (
    "README.md",
    "dataset_0_3_development_spec.md",
    "leakage_audit_preregistration.md",
    "human_annotation_protocol.md",
    "verifier_coverage_matrix_spec.md",
    "correlated_failure_spec.md",
    "outcome_and_escalation_schema.md",
    "proposed_hypotheses_notes.md",
    "phase1_3_p1_spec.json",
    "outcome_records.schema.json",
)


@pytest.fixture(scope="module")
def spec() -> dict[str, Any]:
    return json.loads((SPECS / "phase1_3_p1_spec.json").read_text(encoding="utf-8"))


def _declared(spec: dict[str, Any]) -> set[int]:
    out: set[int] = set()
    for lo, hi in spec["seed_registry"]["declared"].values():
        out |= set(range(lo, hi + 1))
    return out


def test_spec_files_exist_and_carry_attribution() -> None:
    for name in SPEC_FILES:
        text = (SPECS / name).read_text(encoding="utf-8")
        assert "Mariusz Swita" in text, name
        assert "PROPOSED" in text, name


def test_only_the_development_split_was_generated(spec: dict[str, Any]) -> None:
    """P3 replaced the P1/P2 check that datasets/v0.3 does not exist: the development split now
    exists (pinned hash); the confirmatory split and its freeze marker still do not. The frozen
    specification keeps its pre-look state (look counter 0, run false); looks are recorded in the
    look ledger (results/leakage_audit_v3/looks.json)."""
    v03 = ROOT / "datasets" / "v0.3"
    files = sorted(p.relative_to(v03).as_posix() for p in v03.rglob("*") if p.is_file())
    assert files == ["MANIFEST.json", "development/development.jsonl"]
    text = (v03 / "development" / "development.jsonl").read_bytes()
    assert hashlib.sha256(text).hexdigest() == DEV_SPLIT_SHA256
    assert not (v03 / "CONFIRMATORY_FREEZE.json").exists()
    assert not list(ROOT.glob("datasets/**/confirmatory*"))
    assert spec["leakage_audit"]["look_counter"] == {"generator_3.0.0": 0}
    assert spec["leakage_audit"]["run"] is False
    assert spec["dataset_0_3"]["confirmatory_seed"] is None
    assert spec["dataset_0_3"]["confirmatory_guard"]["implemented"] is False
    assert spec["verifier"]["1.1.0"]["status"].startswith("PROPOSED")


def test_dataset_design_arithmetic(spec: dict[str, Any]) -> None:
    d = spec["dataset_0_3"]
    splits = d["splits"]
    assert sum(s["n_cases"] for s in splits.values()) == d["total_design_cases"] == 800
    for s in splits.values():
        assert s["n_correct"] == s["n_corrupted"] == s["n_cases"] // 2
        assert s["per_domain"] * len(d["domains"]) == s["n_cases"]
    m = d["composition_minimums"]
    dev_corrupted_per_domain = splits["development"]["per_domain"] // 2
    assert math.ceil(m["interpretive_share_of_corrupted_per_domain"] * dev_corrupted_per_domain) == 7
    assert m["interpretive_min_domains"] == 3
    assert m["mechanisms_per_domain"] >= 6
    assert m["evidence_layouts_per_domain"] >= 3
    assert m["rationale_styles_per_domain"] >= 3


def test_margins_are_symmetric_and_two_sided(spec: dict[str, Any]) -> None:
    la = spec["leakage_audit"]
    assert la["sidedness"] == "two-sided"
    assert set(la["outcomes"]) == {"pass", "fail", "inconclusive"}
    for key in ("pooled", "per_domain", "evidence_blind_rules"):
        lo, hi = la[key]["interval"]
        assert lo == pytest.approx(0.5 - la[key]["margin"])
        assert hi == pytest.approx(0.5 + la[key]["margin"])
    assert la["pooled"]["margin"] == 0.05
    assert la["per_domain"]["margin"] == 0.08
    assert "F5" in la["margins_status"]
    text = (SPECS / "leakage_audit_preregistration.md").read_text(encoding="utf-8")
    assert "F5" in text and "[0.45, 0.55]" in text


def test_declared_seed_ranges_are_disjoint_and_assigned_within_range(spec: dict[str, Any]) -> None:
    ranges = list(spec["seed_registry"]["declared"].values())
    for i, (lo1, hi1) in enumerate(ranges):
        for lo2, hi2 in ranges[i + 1 :]:
            assert hi1 < lo2 or hi2 < lo1
    declared = _declared(spec)
    a = spec["seed_registry"]["assigned"]
    for v in a.values():
        values = range(v[0], v[1] + 1) if isinstance(v, list) else [v]
        assert set(values) <= declared
    assert spec["dataset_0_3"]["development_seed"] == 300001


def test_declared_seeds_were_never_used_in_code(spec: dict[str, Any]) -> None:
    declared = _declared(spec)
    used = {DEFAULT_SEED, DEFAULT_SEED + 1, DEFAULT_SEED_V2, DEFAULT_SEED_V2 + 1, 0, 1729, 1729 + 500}
    used |= set(DESIGN_SEEDS_TRAIN) | set(DESIGN_SEEDS_TEST) | set(range(1, 41))
    for value in spec["seed_registry"]["used"].values():
        if isinstance(value, list):
            used |= set(range(value[0], value[1] + 1))
    assert not used & declared
    for cfg in sorted((ROOT / "configs").glob("*.json")):
        seed = json.loads(cfg.read_text(encoding="utf-8")).get("seed")
        assert seed not in declared, cfg.name


def _exempt(spec: dict[str, Any]) -> dict[Path, set[int]]:
    """Scoped exemptions (step P3): committed provenance records that must name the declared seeds
    they consumed. Each file may contain only the listed seeds; every other file, and every other
    declared seed in these files, is still checked."""
    a = spec["seed_registry"]["assigned"]
    dev = {spec["dataset_0_3"]["development_seed"]}
    look1 = set(range(a["design_pool_training"][0], a["design_pool_training"][1] + 1))
    look1 |= set(range(a["audit_look_1"][0], a["audit_look_1"][1] + 1))
    look1 |= {a["audit_bootstrap"], a["audit_permutation"], a["audit_model_random_state"]}
    # Phase 1.4 development records and their guard code may name only the development seed, the
    # design pool used for training and the boundaries of the protected ranges (to refuse them).
    declared = spec["seed_registry"]["declared"]
    p14 = dev | set(a["design_pool_training"]) | {declared["design"][1]}
    for key in ("audit", "annotation_reserved_f11", "audit_analysis"):
        p14 |= set(declared[key])
    p14_files = {
        *ROOT.glob("docs/phase1_4_*.md"),
        *ROOT.glob("results/phase1_4/*"),
        ROOT / "oversight_lab" / "logic_leakage_wp1.py",
        ROOT / "tests" / "test_phase1_4_wp1.py",
    }
    return {
        **{path: p14 for path in p14_files},
        ROOT / "datasets" / "v0.3" / "MANIFEST.json": dev,
        ROOT / "results" / "leakage_audit_v3" / "looks.json": look1,
        ROOT / "results" / "leakage_audit_v3" / "look_1.json": look1,
        ROOT / "docs" / "phase1_3_leakage_audit_look1.md": look1 | dev,
    }


def test_scoped_exemptions_are_narrow(spec: dict[str, Any]) -> None:
    ex = _exempt(spec)
    assert all(p.exists() for p in ex), [p for p in ex if not p.exists()]
    assert ex[ROOT / "datasets" / "v0.3" / "MANIFEST.json"] == {spec["dataset_0_3"]["development_seed"]}
    assert len(ex[ROOT / "results" / "leakage_audit_v3" / "looks.json"]) == 8 + 8 + 3


def _seed_fields(obj: Any) -> list[int]:
    out: list[int] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if "seed" in k.lower() and isinstance(v, int) and not isinstance(v, bool):
                out.append(v)
            out += _seed_fields(v)
    elif isinstance(obj, list):
        for v in obj:
            out += _seed_fields(v)
    return out


def test_declared_seeds_absent_from_committed_records(spec: dict[str, Any]) -> None:
    declared = _declared(spec)
    exempt = _exempt(spec)
    seen = 0
    for path in sorted(ROOT.glob("**/*.json*")):
        if SPECS in path.parents or ".venv" in path.parts or path.suffix not in {".json", ".jsonl"}:
            continue
        lines = path.read_text(encoding="utf-8").splitlines() if path.suffix == ".jsonl" else [path.read_text()]
        for line in lines:
            if line.strip():
                values = _seed_fields(json.loads(line))
                seen += len(values)
                assert not set(values) & declared - exempt.get(path, set()), path
    assert seen > 0


_INT = re.compile(r"(?<![\d.])(\d{6})(?![\d.])")


def test_declared_seeds_absent_from_source_text(spec: dict[str, Any]) -> None:
    declared = _declared(spec)
    exempt = _exempt(spec)
    this = Path(__file__).resolve()
    for path in sorted(ROOT.rglob("*")):
        if (
            not path.is_file()
            or path.suffix not in {".py", ".md", ".json", ".yml", ".sh", ".toml", ".cff", ".txt"}
            or SPECS in path.parents
            or path.resolve() == this
            or ".venv" in path.parts
        ):
            continue
        found = {int(m) for m in _INT.findall(path.read_text(encoding="utf-8", errors="replace"))}
        assert not found & declared - exempt.get(path, set()), path


def test_outcome_schema_matches_spec(spec: dict[str, Any]) -> None:
    schema = json.loads((SPECS / "outcome_records.schema.json").read_text(encoding="utf-8"))
    defs = schema["$defs"]
    assert defs["decision_outcome"]["properties"]["outcome"]["enum"] == spec["outcomes_v3"]["categories"]
    assert spec["outcomes_v3"]["escalation_counts_as_detection"] is False
    assert set(defs) == {"decision_outcome", "escalation_resolution", "annotation_record", "annotation_adjudication"}
    for name in ("escalation_resolution", "annotation_record"):
        assert "test_fixture" in defs[name]["properties"]["source"]["enum"]
