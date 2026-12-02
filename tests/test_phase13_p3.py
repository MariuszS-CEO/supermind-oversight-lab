"""Phase 1.3 step P3 records: Dataset 0.3 development split, leakage-audit look 1 and the
SIMULATED experiment_003 run (mock reviewers, development split only).

Nothing here generates or analyses audit-seed data: look 1 is read from its committed result;
the design pool (design seeds may be inspected freely) is regenerated to check its recorded hashes.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from oversight_lab import dataset_v3 as d3
from oversight_lab import leakage_audit_v3 as la
from oversight_lab.cli import main
from oversight_lab.records import find_runs, load_run
from oversight_lab.reporting import SIMULATED_BANNER, markdown_report, png_chunk_types
from oversight_lab.schemas import CaseV3
from oversight_lab.spec_p13 import assigned, audit_look_seeds, development_seed

DEV_SPLIT_SHA256 = "d1fd022d3b9ca579acd081a0e49f9d977f6366e66ea59a69ef6824b64f9ad39c"
DEV_DATASET_HASH = "b47fe8f5ed631c2786f2d3bc85d10bff1438be4dcb64410e1a9ed18d45149fc1"
EXP003_HASHES = {
    "decisions.jsonl": "da0cb9752d9530400ada33285bd0a3cd32cd861567fd25e196d5a139be56d97c",
    "metrics.json": "6722ab9147eba5ddf8c4400ecfc658a125648b7ea721815f69504115bfa3e202",
    "reviewer_records.jsonl": "4422c8a0ea76e68213dbadeb94eb814dd279e506c79cdab6321603fea1314121",
    "statistics.json": "6cff551fb0b07ead4a9caa9a7d9c368a3321a9ce78ff907f621ed6b43f5ec16d",
}


@pytest.fixture(scope="module")
def look1(root):
    return json.loads((root / "results" / "leakage_audit_v3" / "look_1.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def exp003(root) -> Path:
    runs = [r for r in find_runs(root / "results") if r.name.startswith("experiment_003-mock-")]
    assert len(runs) == 1
    return runs[0]


# ----------------------------------------------------------------------------- Dataset 0.3


def test_development_split_manifest(root):
    man = json.loads((root / "datasets" / "v0.3" / "MANIFEST.json").read_text(encoding="utf-8"))
    assert man["split"] == "development" and man["seed"] == development_seed()
    assert man["generator_version"] == d3.GENERATOR_VERSION_V3 and man["n_cases"] == 200
    assert man["files"] == {"development/development.jsonl": DEV_SPLIT_SHA256}
    assert man["dataset_hash"] == DEV_DATASET_HASH
    assert all(r["ok"] for r in man["composition_rules"].values())
    assert man["independent_label_validation"]["label_agreement"] == 200
    lines = (root / "datasets/v0.3/development/development.jsonl").read_text(encoding="utf-8").splitlines()
    cases = [CaseV3.model_validate_json(x) for x in lines]
    assert sum(not c.label.candidate_is_correct for c in cases) == 100
    assert {c.domain.value: sum(x.domain is c.domain for x in cases) for c in cases} == {d.value: 50 for d in d3.Domain}


def test_cli_check_of_dataset_0_3_matches(capsys):
    assert main(["generate-dataset", "--version", "0.3", "--check"]) == 0
    assert capsys.readouterr().out.strip().endswith("MATCH")


# ----------------------------------------------------------------------------- look 1


def test_look_1_result_matches_the_ledger(root, look1):
    text = (root / "results" / "leakage_audit_v3" / "look_1.json").read_text(encoding="utf-8")
    entry = json.loads(la.LOOK_LEDGER.read_text())["generator_3.0.0"][0]
    assert entry["result_sha256"] == hashlib.sha256(text.encode()).hexdigest()
    assert entry["pooled_decision"] == look1["pooled_decision"]
    assert entry["generator_commit"].startswith("f919ee9")
    assert look1["look"] == 1 and look1["test_pool_seeds"] == audit_look_seeds(1)


def test_look_1_covers_the_preregistered_analyses(look1):
    assert look1["n_train"] == look1["n_test"] == 1600 and look1["n_test_corrupted"] == 800
    assert look1["analysis_seeds"] == {
        "bootstrap": assigned("audit_bootstrap"),
        "permutation": assigned("audit_permutation"),
        "model": assigned("audit_model_random_state"),
    }
    assert look1["bootstrap_replicates"] == look1["permutations"] == 2000
    assert set(look1["families"]) == set(la.FAMILIES) | set(la.NOT_EVIDENCE_BLIND)
    for r in look1["families"].values():
        assert {"roc_auc", "ci90", "ci95", "permutation_p_two_sided", "outcome"} <= set(r)
        assert r["permuted_pairs"] == 800
        assert r["inverted_score_adversary"]["outcome"] in ("pass", "fail", "inconclusive")
        assert len(r["by_domain"]) == 4 and r["grouped_cv_within_test_pool"]["null_permutations"] == 200
    gs = look1["generator_specific"]["directions"]
    assert set(gs) == {"train_v2_test_v3", "train_v3_test_v2"} and look1["generator_specific"]["n_v2_train"] == 1920
    assert look1["balance_exploitation_adversary"]["n"] == 1600
    assert look1["heuristic_rules"] and look1["per_mechanism"] and look1["per_stratum"]
    assert set(look1["per_seed"]) == {str(s) for s in audit_look_seeds(1)}
    assert look1["embeddings"].startswith("omitted")
    assert la.pooled_decision(look1) == {
        "pooled_decision": look1["pooled_decision"],
        "pooled_decision_basis": look1["pooled_decision_basis"],
    }


def test_design_pool_hashes_regenerate(look1):
    lo, hi = assigned("design_pool_training")
    pools = [(s, d3.generate_cases_v3(s)) for s in range(lo, hi + 1)]
    for s, p in pools:
        assert look1["pools"]["design"][str(s)] == {"n": 200, "sha256": la.pool_sha256(p)}
    assert look1["pools"]["design_pool_sha256"] == la.pool_sha256([c for _, p in pools for c in p])
    assert look1["pools"]["committed"] is False and set(look1["pools"]["audit"]) == {
        str(s) for s in audit_look_seeds(1)
    }


def test_a_second_run_of_look_1_is_refused_before_anything_happens():
    seeds = audit_look_seeds(1)
    phrase = la.CONFIRM_PHRASE.format(look=1, lo=seeds[0], hi=seeds[-1])
    before = la.LOOK_LEDGER.read_bytes()

    def never(seed: int):
        raise AssertionError("no pool may be generated")

    with pytest.raises(la.LookRefused, match="not the next look"):
        la.run_look(1, phrase, generate=never)
    assert la.LOOK_LEDGER.read_bytes() == before


# ----------------------------------------------------------------------------- experiment_003


def test_experiment_003_config(root):
    cfg = json.loads((root / "configs" / "experiment_003.json").read_text())
    assert cfg["mode"] == "mock" and cfg["metric_definitions"] == "v3" and cfg["escalation_policy"] == "separate"
    assert cfg["dataset"] == {"path": "datasets/v0.3", "split": "development", "expected_sha256": DEV_SPLIT_SHA256}


def test_experiment_003_records(exp003):
    run = load_run(exp003)
    man = run["manifest"]
    assert run["simulated"] and man["label"] == "SIMULATED" and man["mode"] == "mock"
    assert man["content_hashes"] == EXP003_HASHES
    assert man["dataset"]["split_sha256"] == DEV_SPLIT_SHA256 and man["dataset"]["split"] == "development"
    assert man["metric_definitions"] == "v3" and "execution_order" in man
    v3 = run["metrics"]["metrics"]["v3"]
    for cid, block in v3["outcomes"]["conditions"].items():
        assert block["human_resolved"]["available"] is False, cid
        part = block["automated"]["partition"]["corrupted"]
        assert part["rejection"] == pytest.approx(block["automated"]["edr"], abs=1e-6)
        assert sum(part.values()) == pytest.approx(1, abs=1e-5)
    assert set(v3["correlated_failure"]) == {"B", "C", "D5"}
    report = (exp003 / "report.md").read_text(encoding="utf-8")
    assert report == markdown_report(run) and SIMULATED_BANNER in report and "five outcomes" in report


def test_experiment_003_reproduces(root, exp003, capsys):
    cfg = str(root / "configs" / "experiment_003.json")
    assert main(["reproduce", "--config", cfg, "--run", str(exp003)]) == 0
    assert "MISMATCH" not in capsys.readouterr().out


def test_experiment_003_figures_are_clean_pngs(root):
    figs = sorted((root / "figures").glob("exp003_mock_*.png"))
    assert len(figs) == 6
    for p in figs:
        assert set(png_chunk_types(p)) == {"IHDR", "IDAT", "IEND"}


def test_dashboard_reconciliation_covers_experiment_003(root, exp003, capsys):
    import importlib.util

    spec = importlib.util.spec_from_file_location("verify_dashboard", root / "scripts" / "verify_dashboard.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    lines, n, bad = mod.verify(exp003)
    assert bad == 0 and n > 0 and sum("(v3)" in ln for ln in lines) >= 21
    assert mod.main(["--all"]) == 0
    out = capsys.readouterr().out
    assert out.count("dashboard values match") == 3 and "MISMATCH" not in out
