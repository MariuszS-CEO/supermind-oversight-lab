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
