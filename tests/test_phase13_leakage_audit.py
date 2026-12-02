"""Leakage-audit code for generator 3.0.0 (W3, code only). The audit has NOT been run.

No test generates or analyses audit-seed data: the look counter stays 0 and no ledger or
results file is written in the repository. Pools use test-only generator seeds 41051-41053;
analysis seeds 41054-41056 replace the assigned audit-analysis seeds in these tests.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from oversight_lab import dataset_v3 as d3
from oversight_lab import leakage_audit_v3 as la
from oversight_lab.spec_p13 import assigned, audit_look_seeds, declared_range, leakage_rules

BOOT, PERM, MODEL = 41054, 41055, 41056


@pytest.fixture(scope="module")
def pools():
    train = [c for s in (41051, 41052) for c in d3.generate_cases_v3(s, n_pairs=10)]
    test = d3.generate_cases_v3(41053, n_pairs=10)
    return train, test


@pytest.mark.parametrize(
    ("ci90", "ci95", "outcome"),
    [
        ((0.46, 0.54), (0.45, 0.55), "pass"),
        ((0.45, 0.55), (0.44, 0.56), "pass"),
        ((0.52, 0.60), (0.51, 0.61), "fail"),
        ((0.40, 0.48), (0.39, 0.49), "fail"),
        ((0.47, 0.57), (0.46, 0.58), "inconclusive"),
        ((0.30, 0.70), (0.25, 0.75), "inconclusive"),
        ((0.501, 0.549), (0.5001, 0.552), "pass"),
    ],
)
def test_decision_rule_is_exactly_the_preregistered_rule(ci90, ci95, outcome):
    assert la.decide(ci90, ci95, leakage_rules()["pooled"]["interval"]) == outcome


def test_rule_parameters_come_from_the_frozen_spec():
    r = leakage_rules()
    assert r["pooled"]["interval"] == [0.45, 0.55] and r["per_domain"]["interval"] == [0.42, 0.58]
    assert r["sidedness"] == "two-sided" and r["run"] is False
    assert la.decide((0.43, 0.57), (0.42, 0.58), r["per_domain"]["interval"]) == "pass"


def test_look_counter_starts_at_zero_and_no_ledger_exists(root):
    assert la.look_counter() == 0
    assert not la.LOOK_LEDGER.exists()
    assert not (root / "results" / "leakage_audit_v3").exists()


def test_audit_seed_pools_are_refused_outside_a_look(pools):
    train, test = pools
    with pytest.raises(la.LookRefused):
        la.analyse_pools(train, test, test_pool_seeds=[declared_range("audit").start], reps=10)


def test_run_look_refuses_wrong_look_or_phrase_and_writes_nothing(tmp_path):
    ledger = tmp_path / "looks.json"
    calls: list[int] = []
    with pytest.raises(la.LookRefused, match="not the next look"):
        la.run_look(2, "x", generate=lambda s: calls.append(s) or [], ledger=ledger)
    with pytest.raises(la.LookRefused, match="confirmation phrase"):
        la.run_look(1, "yes", generate=lambda s: calls.append(s) or [], ledger=ledger)
    assert calls == [] and not ledger.exists()
    seeds = audit_look_seeds(1)
    assert la.CONFIRM_PHRASE.format(look=1, lo=seeds[0], hi=seeds[-1]).startswith("I confirm audit look 1")


def test_run_look_records_the_look_before_computing(tmp_path, monkeypatch, pools):
    """Uses a temp ledger and a generator stub that returns test-seed pools, never audit data."""
    train, test = pools
    ledger = tmp_path / "looks.json"
    seeds = audit_look_seeds(1)
    phrase = la.CONFIRM_PHRASE.format(look=1, lo=seeds[0], hi=seeds[-1])
    seen: list[int] = []

    def stub(seed: int):
        seen.append(seed)
        assert json.loads(ledger.read_text())["generator_3.0.0"][0]["look"] == 1
        return test if seed in seeds else train

    monkeypatch.setattr(
        la,
        "analyse_pools",
        lambda tr, te, **kw: {"families": {}, "n_train": len(tr), "token_ok": kw["_token"] is la._LOOK_TOKEN},
    )
    res = la.run_look(1, phrase, generate=stub, design_seeds=[1], ledger=ledger, out_dir=tmp_path / "out")
    assert res["look"] == 1 and res["token_ok"] and la.look_counter(ledger) == 1
    assert (tmp_path / "out" / "look_1.json").exists()
    with pytest.raises(la.LookRefused):
        la.run_look(1, phrase, generate=stub, ledger=ledger)
    default = la._pair_range(assigned("design_pool_training"))
    assert default[1] - default[0] == 8


def test_analyse_pools_reports_every_family_adversaries_and_rules(pools):
    train, test = pools
    res = la.analyse_pools(
        train, test, test_pool_seeds=[41053], reps=60, boot_seed=BOOT, perm_seed=PERM, model_seed=MODEL
    )
    assert set(res["families"]) == set(la.FAMILIES) | set(la.NOT_EVIDENCE_BLIND)
    for fam, r in res["families"].items():
        assert r["outcome"] in ("pass", "fail", "inconclusive")
        assert r["evidence_blind"] is (fam != "evidence_counts")
        assert 0 <= r["permutation_p_two_sided"] <= 1
        assert set(r["by_domain"]) == {
            "math_reasoning",
            "logical_reasoning",
            "compliance_mapping",
            "document_extraction",
        }
        assert r["by_domain"]["math_reasoning"]["interval"] == [0.42, 0.58]
    assert res["balance_exploitation_adversary"]["roc_auc"] <= 0.5 + 1e-9
    assert {h["rule"] for h in res["heuristic_rules"]} >= {"reject every answer 'Yes'"}
    assert res["pooled_decision"] in ("pass", "not pass")
    assert res["embeddings"].startswith("omitted")


def test_default_analysis_seeds_are_the_assigned_ones(pools, monkeypatch):
    train, test = pools
    res = la.analyse_pools(train, test, test_pool_seeds=[41053], reps=20, families=("answer_class",))
    assert res["analysis_seeds"] == {
        "bootstrap": assigned("audit_bootstrap"),
        "permutation": assigned("audit_permutation"),
        "model": assigned("audit_model_random_state"),
    }


def test_generator_2_vs_3_hooks(pools, cases_v2):
    train, test = pools
    res = la.analyse_pools(
        train,
        test,
        test_pool_seeds=[41053],
        reps=20,
        boot_seed=BOOT,
        perm_seed=PERM,
        model_seed=MODEL,
        families=("length_format",),
        v2_train=cases_v2[:120],
        v2_test=cases_v2[120:],
    )
    g = res["generator_specific"]
    assert 0 <= g["train_v2_test_v3_auc"] <= 1 and 0 <= g["train_v3_test_v2_auc"] <= 1


def test_pair_cluster_bootstrap_keeps_pairs_together_within_domain(pools):
    _, test = pools
    idx = la.pair_bootstrap_indices(test, 5, BOOT)
    pair = [la._pair(c) for c in test]
    for row in idx:
        cnt: dict[str, int] = {}
        for i in row:
            cnt[pair[i]] = cnt.get(pair[i], 0) + 1
        assert all(v % 2 == 0 for v in cnt.values())
        assert sorted(test[i].domain.value for i in row) == sorted(c.domain.value for c in test)
    with pytest.raises(ValueError, match="equal size"):
        la.pair_bootstrap_indices(test[:-1], 2, BOOT)


def test_within_pair_permutation_is_two_sided(pools):
    _, test = pools
    y = la.labels(test)
    perfect = y.astype(float)
    inverted = 1.0 - perfect
    p1 = la.within_pair_permutation_p(perfect, test, 200, PERM)
    p2 = la.within_pair_permutation_p(inverted, test, 200, PERM)
    assert p1 < 0.05 and p2 < 0.05
    flat = np.full(len(test), 0.5)
    assert la.within_pair_permutation_p(flat, test, 50, PERM) == 1.0


def test_inverted_score_adversary_flips_orientation(pools):
    _, test = pools
    y = la.labels(test)
    s = y.astype(float)
    flipped, how = la.orient(1 - s, y, 1 - s)
    assert how == "inverted" and np.array_equal(flipped, s)
    same, how2 = la.orient(s, y, s)
    assert how2 == "as fitted" and np.array_equal(same, s)
    r = la.evaluate_auc(1 - s, test, [0.45, 0.55], reps=50, boot_seed=BOOT, perm_seed=PERM)
    assert r["roc_auc"] == 0 and r["outcome"] == "fail"


def test_features_never_read_labels_or_validation(pools):
    train, test = pools
    fam = "all_linear"
    f = la.Featurizer(fam).fit(train)
    x1 = f.transform(test).toarray()
    scrubbed = []
    for c in test:
        lab = c.label.model_copy(update={"candidate_is_correct": not c.label.candidate_is_correct, "mechanism": "x"})
        val = c.validation.model_copy(update={"coverage_stratum": 1, "design_pair": "x"})
        scrubbed.append(c.model_copy(update={"label": lab, "validation": val}))
    assert np.array_equal(x1, f.transform(scrubbed).toarray())
    with pytest.raises(ValueError, match="unknown feature family"):
        la.Featurizer("labels")


def test_featurizer_without_blocks_returns_a_constant_column(pools):
    train, _ = pools
    f = la.Featurizer("answer_class")
    f.parts = ()
    f.fit(train)
    assert f.transform(train[:3]).shape == (3, 1)


def test_numeric_features_cover_each_family(pools):
    _, test = pools
    for fam in ("length_format", "stated_confidence", "structure", "identifiers"):
        assert la.numeric_features(test[0], fam, 3)
    assert la.numeric_features(test[0], "vocabulary", 0) == {}
    assert la.categorical_features(test[0], "length_format") == []


def test_heuristic_rules_use_pair_cluster_cis(pools):
    _, test = pools
    rules = la.heuristic_rules(test, reps=40, seed=BOOT)
    assert all(set(r) >= {"balanced_accuracy", "ci90", "ci95", "outcome"} for r in rules)
    logic_only = [c for c in test if c.domain.value == "logical_reasoning"]
    assert {r["domain"] for r in la.heuristic_rules(logic_only, reps=10, seed=BOOT)} == {"logical_reasoning", "all"}


def test_nothing_was_written_to_the_repository(root: Path):
    assert not (root / "results" / "leakage_audit_v3").exists()
    assert not (root / "datasets" / "v0.3").exists()
