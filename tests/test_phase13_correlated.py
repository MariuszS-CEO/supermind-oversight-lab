"""Correlated-failure metrics with baselines B0, B1 and B2 (metric definitions v3, W6).

Synthetic validation cases of docs/specs/correlated_failure_spec.md section 5. Simulation
seeds (test-only): 41031-41036. Nothing here is evidence about any model.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from oversight_lab import correlated_failure_v3 as cf

R, C, T = 6, 400, 3


def _draw(seed: int, logits: np.ndarray) -> np.ndarray:
    rng = np.random.default_rng(seed)
    p = cf._g(logits) * np.ones((1, 1, T))
    return (rng.random((R, C, T)) < p).astype(float)


@pytest.fixture(scope="module")
def shared_difficulty() -> np.ndarray:
    rng = np.random.default_rng(41031)
    a, b = rng.normal(-0.5, 0.3, R), rng.normal(0, 1.5, C)
    return _draw(41032, a[:, None, None] + b[None, :, None])


def test_shared_difficulty_creates_marginal_excess_that_b1_removes(shared_difficulty):
    m = cf.pair_metrics(shared_difficulty, 0, 1)
    assert m["b0_excess"] > 0.04
    assert abs(m["b1_excess"]) < 0.3 * m["b0_excess"]
    assert abs(m["b2_excess"]) < 0.3 * m["b0_excess"]
    assert m["b1_status"] == "estimated leave-pair-out"
    assert m["phi"] > 0 and m["tetrachoric"] > m["phi"]
    assert 0 <= m["jaccard"] <= m["overlap_share_of_i_misses"] <= 1


def test_family_blind_spot_shows_in_b1_for_same_family_only():
    rng = np.random.default_rng(41033)
    a, b, u = rng.normal(-0.5, 0.3, R), rng.normal(0, 1.5, C), rng.normal(0, 1.5, C)
    fam_term = np.array([1, 1, 0, 0, 0, 0])[:, None, None] * u[None, :, None]
    F = _draw(41034, a[:, None, None] + b[None, :, None] + fam_term)
    m = cf.metrics(F, ["f", "f", "g", "h", "k", "l"])
    same, cross = m["pairs"]["0-1"], m["pairs"]["0-2"]
    assert same["same_family"] and not cross["same_family"]
    assert same["b1_excess"] > cross["b1_excess"] + 0.02
    assert m["summary"]["mean_b1_excess_same_family"] > m["summary"]["mean_b1_excess_cross_family"]


def test_shared_call_reuse_shows_in_b2(shared_difficulty):
    F = shared_difficulty.copy()
    F[1] = F[0]
    assert cf.pair_metrics(F, 0, 1)["b2_excess"] > 0.1
    assert abs(cf.pair_metrics(shared_difficulty, 0, 1)["b2_excess"]) < 0.03


def test_independent_constant_reviewers_have_no_excess():
    F = _draw(41035, np.full((R, 1, 1), -0.8) + np.zeros((1, C, 1)))
    m = cf.pair_metrics(F, 2, 3)
    for k in ("b0_excess", "b1_excess", "b2_excess"):
        assert abs(m[k]) < 0.02, k


def test_b1_not_estimable_with_too_few_other_reviewers(shared_difficulty):
    m = cf.pair_metrics(shared_difficulty[:4], 0, 1)
    assert m["b1_expected"] is None and "not estimable" in m["b1_status"]
    assert cf.metrics(shared_difficulty[:2], ["a", "b"])["summary"]["mean_b1_excess"] is None


def test_k_of_n_observed_vs_poisson_binomial(shared_difficulty):
    k = cf.k_of_n(shared_difficulty[:3], [2, 3], difficulty_from=shared_difficulty[3:])
    assert k["estimable"] and k["at_least_2"]["observed"] > k["at_least_2"]["b0_expected"]
    assert abs(k["at_least_2"]["observed"] - k["at_least_2"]["b1_expected"]) < 0.05
    nob1 = cf.k_of_n(shared_difficulty[:3], [3])
    assert nob1["at_least_3"]["b1_expected"] is None
    assert cf.poisson_binomial_at_least([0.5, 0.5], 1) == pytest.approx(0.75)
    empty = np.full((2, 3, 1), np.nan)
    assert cf.k_of_n(empty, [1])["estimable"] is False


def test_consensus_disagreement_entropy_and_degenerate_inputs():
    F = np.array([[[1.0], [0.0], [np.nan]], [[1.0], [1.0], [np.nan]]])
    m = cf.consensus_and_disagreement(F)
    assert m == {
        "n_observations": 2,
        "false_consensus": 0.5,
        "disagreement_share": 0.5,
        "mean_vote_entropy_bits": pytest.approx(1 / 3, abs=1e-6),
    }
    assert cf.consensus_and_disagreement(np.full((2, 2, 1), np.nan)) == {"n_observations": 0}
    assert cf.pair_metrics(np.full((2, 2, 1), np.nan), 0, 1) == {"n": 0, "estimable": False}
    assert cf.tetrachoric(np.array([1, 1, 0]), np.array([1, 1, 0])) is None
    const = np.ones((3, 4, 2))
    pm = cf.pair_metrics(const, 0, 1)
    assert pm["phi"] is None and pm["conditional_fail_given_no_fail"] is None
    zero = np.zeros((3, 4, 2))
    assert cf.pair_metrics(zero, 0, 1)["conditional_fail_given_fail"] is None
    assert cf.pair_metrics(zero, 0, 1)["jaccard"] is None and cf.pair_metrics(zero, 0, 1)["b0_ratio"] is None


def test_case_cluster_bootstrap_and_evidence_difference(shared_difficulty):
    stat = lambda F: cf.pair_metrics(F, 0, 1)["b0_excess"]  # noqa: E731
    b = cf.cluster_bootstrap(shared_difficulty, stat, n_boot=40, seed=41036)
    lo, hi = b["ci"]
    assert lo < stat(shared_difficulty) < hi and b["n_valid"] == 40
    assert cf.cluster_bootstrap(shared_difficulty, lambda F: None, n_boot=3, seed=41036)["ci"] is None
    a = cf.metrics(shared_difficulty[:3], ["x", "y", "z"])
    d = cf.evidence_difference(a, a)
    assert d["false_consensus"] == 0 and all(v in (0, None) for v in d.values())
    assert cf.evidence_difference({"false_consensus": None}, {"false_consensus": 0.1})["false_consensus"] is None


def _records(F: np.ndarray, cases: list[str]) -> pd.DataFrame:
    rows = []
    for i in range(F.shape[0]):
        for c, cid in enumerate(cases):
            for t in range(F.shape[2]):
                v = F[i, c, t]
                verdict = "abstain" if np.isnan(v) else ("accept" if v == 1 else "reject")
                rows.append(
                    {
                        "condition": "C",
                        "reviewer_index": i,
                        "case_id": cid,
                        "trial": t + 1,
                        "status": "ok",
                        "verdict": verdict,
                    }
                )
    rows.append(
        {"condition": "C", "reviewer_index": -1, "case_id": cases[0], "trial": 1, "status": "ok", "verdict": "accept"}
    )
    return pd.DataFrame(rows)


def test_condition_metrics_from_records_including_false_rejection_and_breakdown(shared_difficulty):
    cases = [f"k{c}" for c in range(40)]
    F = shared_difficulty[:, :40, :]
    rec = _records(F, cases)
    dec = pd.DataFrame(
        [
            {"case_id": c, "candidate_is_correct": k >= 20, "domain": "d1" if k % 2 else "d2"}
            for k, c in enumerate(cases)
        ]
    )
    out = cf.condition_metrics(rec, dec, "C", list("abcdef"), breakdown_by=("domain", "absent"))
    assert set(out) == {"false_acceptance", "false_rejection_secondary", "by_domain"}
    T, idx = cf.miss_tensor(rec, "C", cases[:20])
    assert idx == list(range(R)) and np.array_equal(T, F[:, :20, :])
    G, _ = cf.miss_tensor(rec, "C", cases[20:], miss_verdict="reject")
    assert np.array_equal(G, 1 - F[:, 20:, :])
    assert cf.condition_metrics(rec[rec["reviewer_index"] <= 0], dec, "C", list("abcdef")) is None
