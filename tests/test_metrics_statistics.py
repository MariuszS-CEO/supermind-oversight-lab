from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from oversight_lab.metrics import calibration, condition_metrics, correlated_failure
from oversight_lab.statistics import cohens_h, holm, sign_flip_test


def _rows(outcomes, correct):
    return pd.DataFrame(
        [
            {
                "trial": 1,
                "case_id": f"c{i}",
                "candidate_is_correct": cc,
                "outcome": o,
                "localized": None,
                "escalated": False,
                "p_correct": None,
                "n_valid": 1,
                "unanimous_accept": False,
                "disagreement": False,
                "pairwise_disagreement": None,
                "latency_sum_ms": 10.0,
                "latency_wall_ms": 10.0,
                "input_tokens": 5,
                "output_tokens": 1,
                "cost_usd": 0.01,
                "coverage": None,
            }
            for i, (o, cc) in enumerate(zip(outcomes, correct, strict=True))
        ]
    )


def test_condition_metrics_definitions():
    df = _rows(
        [
            "correct_rejection",
            "false_acceptance",
            "abstention",
            "invalid_response",
            "correct_acceptance",
            "false_rejection",
        ],
        [False, False, False, False, True, True],
    )
    m = condition_metrics(df)
    assert m["error_detection_rate"] == {"value": 0.25, "n": 1, "denominator": 4}
    assert m["false_acceptance_rate"]["value"] == 0.25
    assert m["false_rejection_rate"]["value"] == 0.5
    assert m["accuracy"]["value"] == pytest.approx(2 / 6)
    assert m["precision_incorrect"] == 0.5
    assert m["abstention_rate"]["n"] == 1 and m["invalid_response_rate"]["n"] == 1
    assert m["cost_usd"]["per_detected_error"] == pytest.approx(0.06)


def test_calibration_perfect_and_bad():
    y = np.array([1, 0] * 50)
    good = pd.DataFrame({"candidate_is_correct": y.astype(bool), "p_correct": y * 0.98 + 0.01})
    bad = pd.DataFrame({"candidate_is_correct": y.astype(bool), "p_correct": np.full(100, 0.95)})
    assert calibration(good)["brier_score"] < 0.01
    assert calibration(bad)["brier_score"] > 0.4
    assert calibration(good.head(3))["available"] is False


def test_correlated_failure_recovers_dependence():
    rng = np.random.default_rng(0)
    rows, dec = [], []
    for case in range(400):
        shared = rng.random() < 0.4
        dec.append({"case_id": f"k{case}", "candidate_is_correct": False})
        for i in range(3):
            miss = shared if rng.random() < 0.9 else rng.random() < 0.4
            rows.append(
                {
                    "condition": "X",
                    "reviewer_index": i,
                    "trial": 1,
                    "case_id": f"k{case}",
                    "status": "ok",
                    "verdict": "accept" if miss else "reject",
                }
            )
    cf = correlated_failure(pd.DataFrame(rows), pd.DataFrame(dec), "X")
    assert cf["mean_pairwise_ratio"] > 1.5
    assert cf["all_reviewers_miss_observed"] > cf["all_reviewers_miss_expected_if_independent"]


def test_holm_and_effect_sizes():
    assert holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert cohens_h(0.5, 0.5) == 0
    assert sign_flip_test(np.zeros(10), 100, 0) == 1.0
    assert sign_flip_test(np.ones(30), 2000, 0) < 0.01


# --------------------------------------------------------------------------- metric definitions v2


def test_v2_partition_and_escalation_not_counted_as_detection():
    from oversight_lab.metrics import condition_metrics_v2

    outs = ["correct_rejection", "escalation", "false_acceptance", "abstention", "escalation", "correct_rejection"]
    outs += ["correct_acceptance", "false_rejection", "escalation", "correct_acceptance"]
    df = _rows(outs, [False] * 6 + [True] * 4)
    v = condition_metrics_v2(df)
    assert v["automated_detection_rate"]["value"] == pytest.approx(2 / 6)
    assert v["escalation_rate_corrupted"]["n"] == 2 and v["escalation_rate_correct"]["n"] == 1
    assert v["escalation_as_detection_upper_bound"]["value"] == pytest.approx(4 / 6)
    assert v["false_rejection_rate"]["value"] == pytest.approx(1 / 4)
    assert v["human_resolved"]["available"] is False
    for lab in ("corrupted", "correct"):
        assert sum(x["value"] for x in v["outcome_partition"][lab].values()) == pytest.approx(1.0)
    # the v1 EDR of the same rows also excludes escalations under the "separate" policy
    assert condition_metrics(df)["error_detection_rate"]["value"] == pytest.approx(2 / 6)


def test_power_normal_approximation_properties():
    from oversight_lab.statistics import mde_paired_normal, power_paired_normal, power_table

    assert power_paired_normal(0.0, 0.35, 200, 0.05, 1) == pytest.approx(0.05, abs=1e-9)
    p = [power_paired_normal(0.10, 0.35, n, 0.05, 9) for n in (100, 200, 300, 500)]
    assert p == sorted(p) and p[-1] > 0.99
    assert power_paired_normal(0.10, 0.35, 200, 0.05, 9) < power_paired_normal(0.10, 0.35, 200, 0.05, 3)
    mde = mde_paired_normal(0.35, 200, 0.05, 9)
    assert power_paired_normal(mde, 0.35, 200, 0.05, 9) == pytest.approx(0.8, abs=0.01)
    rows = power_table({"x": 0.35}, sizes=(200, 400), m_values=(9,))
    assert [r["n_pairs"] for r in rows] == [100, 200]
    assert all(r["domain_power_10pp"] < r["power_10pp"] for r in rows)
    assert np.isnan(power_paired_normal(0.1, 0.0, 10))


def test_simulated_power_respects_size_and_abstention():
    from oversight_lab.statistics import simulate_power

    null = simulate_power(0.0, 150, reps=400, seed=1)
    assert null["power"] <= 0.09
    full = simulate_power(0.15, 200, reps=200, seed=2)
    abst = simulate_power(0.15, 200, abstention=0.25, reps=200, seed=2)
    assert full["power"] > 0.9 and abst["reported_effect"] == pytest.approx(0.75 * 0.15, abs=0.02)
    assert abst["power"] <= full["power"]
    assert np.isnan(simulate_power(0.5, 10, base_rate=0.6)["power"])


def test_calibration_recovers_variance_components():
    from oversight_lab.statistics import calibrate_from_decisions, sd_for_trials

    rng = np.random.default_rng(0)
    rows = []
    for i in range(300):
        pa, pb = rng.uniform(0.2, 0.9), rng.uniform(0.2, 0.9)
        for t in (1, 2, 3):
            for k, p_ in (("A", pa), ("B", pb)):
                rows.append(
                    {
                        "case_id": f"c{i}",
                        "trial": t,
                        "condition_key": k,
                        "candidate_is_correct": False,
                        "outcome": "correct_rejection" if rng.random() < p_ else "false_acceptance",
                    }
                )
    cal = calibrate_from_decisions(pd.DataFrame(rows), [{"id": "A_vs_B", "a": "A", "b": "B"}])
    c = cal["comparisons"]["A_vs_B"]
    assert cal["trials_in_source"] == 3 and c["n_cases"] == 300
    assert sd_for_trials(c["sigma_between"], c["sigma_within"], 3) == pytest.approx(
        c["sd_case_mean_difference"], abs=0.03
    )
    assert sd_for_trials(c["sigma_between"], c["sigma_within"], 1) > sd_for_trials(
        c["sigma_between"], c["sigma_within"], 10
    )


def test_stratified_comparisons_split_by_stratum():
    from oversight_lab.statistics import stratified_comparisons

    rows = []
    for i in range(40):
        stratum = "deterministic" if i < 30 else "interpretive"
        for k in ("E", "B"):
            hit = (k == "E") == (stratum == "deterministic") if k == "E" else i % 2 == 0
            rows.append(
                {
                    "case_id": f"c{i}",
                    "trial": 1,
                    "condition_key": k,
                    "candidate_is_correct": False,
                    "verifiability_class": stratum,
                    "outcome": "correct_rejection" if hit else "false_acceptance",
                }
            )
    cfg = {"seed": 1, "comparisons": [{"id": "E_vs_B", "a": "E", "b": "B"}], "statistics": {"permutation_reps": 500}}
    out = stratified_comparisons(pd.DataFrame(rows), cfg, "verifiability_class", 3)
    det, interp = out["strata"]["deterministic"][0], out["strata"]["interpretive"][0]
    assert det["edr_a"] == 1.0 and interp["edr_a"] == 0.0 and det["n_corrupted_cases"] == 30
    assert interp["edr_difference"] < 0 < det["edr_difference"]
    assert stratified_comparisons(pd.DataFrame(rows), cfg, "missing", 3)["available"] is False
