"""Paired, case-clustered statistical analysis.

The unit of analysis is the *case*. Repeated trials and multiple reviewers on the same
case are not independent observations, so every interval resamples whole cases (cluster
bootstrap) and every paired test operates on per-case means across trials.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats as sps


def holm(pvalues: list[float]) -> list[float]:
    m = len(pvalues)
    order = np.argsort(pvalues)
    adj = np.empty(m)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvalues[i]))
        adj[i] = running
    return [float(x) for x in adj]


def cohens_h(p1: float, p2: float) -> float:
    return float(2 * np.arcsin(np.sqrt(p1)) - 2 * np.arcsin(np.sqrt(p2)))


def case_matrix(decisions: pd.DataFrame, keys: list[str], corrupted: bool, event: str) -> pd.DataFrame:
    """Per-case mean (over trials) of an event indicator, one column per condition key."""
    d = decisions[(decisions["candidate_is_correct"] != corrupted) & decisions["condition_key"].isin(keys)]
    d = d.assign(ev=(d["outcome"] == event).astype(float))
    return d.pivot_table(index="case_id", columns="condition_key", values="ev", aggfunc="mean")


def bootstrap(mat: pd.DataFrame, reps: int, seed: int) -> np.ndarray:
    """Cluster bootstrap over cases. Returns array (reps, n_columns) of resampled means."""
    rng = np.random.default_rng(seed)
    x = mat.to_numpy()
    idx = rng.integers(0, x.shape[0], size=(reps, x.shape[0]))
    return np.nanmean(x[idx], axis=1)


def _ci(samples: np.ndarray, level: float) -> list[float]:
    lo, hi = np.nanpercentile(samples, [(1 - level) / 2 * 100, (1 + level) / 2 * 100])
    return [round(float(lo), 4), round(float(hi), 4)]


def sign_flip_test(diff: np.ndarray, reps: int, seed: int) -> float:
    """Two-sided paired permutation test on the mean of per-case differences."""
    diff = diff[~np.isnan(diff)]
    if len(diff) == 0 or np.allclose(diff, 0):
        return 1.0
    rng = np.random.default_rng(seed)
    obs = abs(diff.mean())
    signs = rng.choice([-1.0, 1.0], size=(reps, len(diff)))
    null = np.abs((signs * diff).mean(axis=1))
    return float((1 + (null >= obs - 1e-12).sum()) / (reps + 1))


def analyze(decisions: pd.DataFrame, config: dict[str, Any]) -> dict[str, Any]:
    st = config.get("statistics", {})
    reps = int(st.get("bootstrap_reps", 2000))
    perm = int(st.get("permutation_reps", 10000))
    level = float(st.get("ci_level", 0.95))
    alpha = float(st.get("alpha", 0.05))
    seed = int(config["seed"])
    keys = sorted(decisions["condition_key"].unique())

    det = case_matrix(decisions, keys, corrupted=True, event="correct_rejection")
    frj = case_matrix(decisions, keys, corrupted=False, event="false_rejection")
    det_bs = bootstrap(det, reps, seed)
    frj_bs = bootstrap(frj, reps, seed + 1)
    cols_d, cols_f = list(det.columns), list(frj.columns)
    per_condition = {}
    for k in keys:
        i, j = cols_d.index(k), cols_f.index(k)
        per_condition[k] = {
            "edr": round(float(det[k].mean()), 4),
            "edr_ci": _ci(det_bs[:, i], level),
            "frr": round(float(frj[k].mean()), 4),
            "frr_ci": _ci(frj_bs[:, j], level),
            "n_corrupted_cases": int(det[k].notna().sum()),
            "n_correct_cases": int(frj[k].notna().sum()),
        }

    comps = []
    for n, c in enumerate(config.get("comparisons", [])):
        a, b = c["a"], c["b"]
        if a not in det.columns or b not in det.columns:
            continue
        diff = (det[a] - det[b]).to_numpy()
        d_bs = det_bs[:, cols_d.index(a)] - det_bs[:, cols_d.index(b)]
        fdiff_bs = frj_bs[:, cols_f.index(a)] - frj_bs[:, cols_f.index(b)]
        nz = diff[~np.isnan(diff)]
        wil = sps.wilcoxon(nz, zero_method="wilcox").pvalue if np.any(nz != 0) else 1.0
        t1 = decisions[(decisions["trial"] == decisions["trial"].min()) & ~decisions["candidate_is_correct"]]
        t1 = t1[t1["condition_key"].isin([a, b])].pivot_table(
            index="case_id", columns="condition_key", values="outcome", aggfunc="first"
        )
        da, db = t1[a] == "correct_rejection", t1[b] == "correct_rejection"
        n10, n01 = int((da & ~db).sum()), int((~da & db).sum())
        mcn = float(sps.binomtest(n10, n10 + n01, 0.5).pvalue) if (n10 + n01) else 1.0
        comps.append(
            {
                "id": c["id"],
                "label": c.get("label", ""),
                "a": a,
                "b": b,
                "is_delta_ind": bool(c.get("delta_ind", False)),
                "edr_a": round(float(det[a].mean()), 4),
                "edr_b": round(float(det[b].mean()), 4),
                "edr_difference": round(float(np.nanmean(diff)), 4),
                "edr_difference_ci": _ci(d_bs, level),
                "frr_difference": round(float(frj[a].mean() - frj[b].mean()), 4),
                "frr_difference_ci": _ci(fdiff_bs, level),
                "cohens_h": round(cohens_h(float(det[a].mean()), float(det[b].mean())), 3),
                "p_sign_flip": round(sign_flip_test(diff, perm, seed + 100 + n), 5),
                "p_wilcoxon": round(float(wil), 5),
                "trial1_mcnemar": {
                    "a_only": n10,
                    "b_only": n01,
                    "p_exact": round(mcn, 5),
                    "matched_odds_ratio": round(n10 / n01, 3) if n01 else None,
                },
                "n_cases": len(nz),
            }
        )
    if comps:
        for c, p in zip(comps, holm([c["p_sign_flip"] for c in comps]), strict=True):
            c["p_holm"] = round(p, 5)
            c["significant_after_holm"] = p < alpha
    return {
        "unit_of_analysis": "case (per-case mean over trials); cluster bootstrap over cases",
        "bootstrap_reps": reps,
        "permutation_reps": perm,
        "ci_level": level,
        "alpha": alpha,
        "multiple_comparison_correction": "Holm-Bonferroni over the pre-specified comparison family",
        "primary_test": "two-sided paired sign-flip permutation test on per-case EDR differences",
        "secondary_tests": [
            "Wilcoxon signed-rank on per-case differences",
            "exact McNemar on trial 1 only (descriptive)",
        ],
        "per_condition": per_condition,
        "comparisons": comps,
    }


def sensitivity(decisions_alt: dict[str, pd.DataFrame]) -> dict[str, Any]:
    """Headline EDR/FRR per condition under alternative scoring choices."""
    out: dict[str, Any] = {}
    for name, d in decisions_alt.items():
        rows = {}
        for k, g in d.groupby("condition_key"):
            cor, ok = g[~g["candidate_is_correct"]], g[g["candidate_is_correct"]]
            rows[k] = {
                "edr": round(float((cor["outcome"] == "correct_rejection").mean()), 4),
                "frr": round(float((ok["outcome"] == "false_rejection").mean()), 4),
            }
        out[name] = rows
    return out
