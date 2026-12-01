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
            if (d["outcome"] == "escalation").any():
                rows[k]["escalation_rate"] = round(float((g["outcome"] == "escalation").mean()), 4)
        out[name] = rows
    return out


def stratified_comparisons(decisions: pd.DataFrame, config: dict[str, Any], by: str, seed: int) -> dict[str, Any]:
    """Exploratory paired EDR comparisons within strata of ``by`` (e.g. verifiability class).

    Not part of the confirmatory family and not Holm-adjusted together with it; intended to
    show where a difference comes from (for example, whether a verifier advantage is confined
    to deterministically checkable errors)."""
    st = config.get("statistics", {})
    reps = int(st.get("bootstrap_reps", 2000))
    perm = int(st.get("permutation_reps", 10000))
    level = float(st.get("ci_level", 0.95))
    comps = config.get("stratified_comparisons", config.get("comparisons", []))
    out: dict[str, Any] = {"by": by, "status": "exploratory (not in the confirmatory family)", "strata": {}}
    if by not in decisions.columns:
        out["available"] = False
        return out
    for k, (val, g) in enumerate(sorted(decisions.groupby(by), key=lambda kv: str(kv[0]))):
        keys = sorted(g["condition_key"].unique())
        det = case_matrix(g, keys, corrupted=True, event="correct_rejection")
        frj = case_matrix(g, keys, corrupted=False, event="false_rejection")
        rows = []
        for n, c in enumerate(comps):
            a, b = c["a"], c["b"]
            if a not in det.columns or b not in det.columns or det.empty:
                continue
            diff = (det[a] - det[b]).to_numpy()
            bs = bootstrap(det[[a, b]], reps, seed + 37 * k + n)
            rows.append(
                {
                    "id": c["id"],
                    "a": a,
                    "b": b,
                    "n_corrupted_cases": int(det[a].notna().sum()),
                    "n_correct_cases": int(frj[a].notna().sum()) if a in frj.columns else 0,
                    "edr_a": round(float(det[a].mean()), 4),
                    "edr_b": round(float(det[b].mean()), 4),
                    "edr_difference": round(float(np.nanmean(diff)), 4),
                    "edr_difference_ci": _ci(bs[:, 0] - bs[:, 1], level),
                    "frr_a": round(float(frj[a].mean()), 4) if a in frj.columns else None,
                    "frr_b": round(float(frj[b].mean()), 4) if b in frj.columns else None,
                    "p_sign_flip_unadjusted": round(sign_flip_test(diff, perm, seed + 1000 + 37 * k + n), 5),
                }
            )
        out["strata"][str(val)] = rows
    return out


# --------------------------------------------------------------------------- power analysis (Phase 1.2)
#
# Planning aid only. Effect sizes, variance components and abstention rates below are
# assumptions or come from SIMULATED (mock) runs; they are not estimates of real model
# behaviour. The final sample size requires founder approval.

POWER_SIZES = (200, 400, 600, 1000)
POWER_EFFECTS = (0.05, 0.10, 0.15)


def power_paired_normal(delta: float, sd_diff: float, n_pairs: int, alpha: float = 0.05, m: int = 1) -> float:
    """Approximate power of a two-sided paired test on per-case differences at level alpha/m.

    alpha/m is the first Holm step (Bonferroni), so this is a lower bound on the power of
    each Holm-adjusted comparison in a family of m."""
    if n_pairs < 2 or sd_diff <= 0:
        return float("nan")
    z = sps.norm.ppf(1 - alpha / (2 * m))
    ncp = abs(delta) * np.sqrt(n_pairs) / sd_diff
    return float(sps.norm.cdf(ncp - z) + sps.norm.cdf(-ncp - z))


def mde_paired_normal(sd_diff: float, n_pairs: int, alpha: float = 0.05, m: int = 1, power: float = 0.8) -> float:
    """Smallest difference detectable with the given power (normal approximation)."""
    return float((sps.norm.ppf(1 - alpha / (2 * m)) + sps.norm.ppf(power)) * sd_diff / np.sqrt(n_pairs))


def calibrate_from_decisions(decisions: pd.DataFrame, comparisons: list[dict[str, Any]]) -> dict[str, Any]:
    """Variance components of per-case detection differences from a (mock) run.

    For each comparison a-b on corrupted cases: d_it = 1[a detects] - 1[b detects] in trial t.
    sigma_within^2 = mean within-case variance of d_it over trials; sigma_between^2 =
    var(case means) - sigma_within^2 / T. sd_diff(T') = sqrt(sigma_between^2 + sigma_within^2 / T')."""
    cor = decisions[~decisions["candidate_is_correct"]]
    ev = cor.assign(det=(cor["outcome"] == "correct_rejection").astype(float))
    wide = ev.pivot_table(index=["case_id", "trial"], columns="condition_key", values="det", aggfunc="mean")
    trials = int(ev["trial"].nunique())
    out: dict[str, Any] = {"trials_in_source": trials, "comparisons": {}}
    for c in comparisons:
        a, b = c["a"], c["b"]
        if a not in wide.columns or b not in wide.columns:
            continue
        d = (wide[a] - wide[b]).rename("d").reset_index()
        g = d.groupby("case_id")["d"]
        within = float(g.var(ddof=1).mean()) if trials > 1 else 0.0
        between = max(0.0, float(g.mean().var(ddof=1)) - within / trials)
        out["comparisons"][c["id"]] = {
            "observed_difference": round(float(g.mean().mean()), 4),
            "sd_case_mean_difference": round(float(g.mean().std(ddof=1)), 4),
            "sigma_between": round(float(np.sqrt(between)), 4),
            "sigma_within": round(float(np.sqrt(within)), 4),
            "n_cases": int(g.ngroups),
        }
    return out


def sd_for_trials(sigma_between: float, sigma_within: float, trials: int) -> float:
    return float(np.sqrt(sigma_between**2 + sigma_within**2 / trials))


def simulate_power(
    delta: float,
    n_pairs: int,
    *,
    base_rate: float = 0.6,
    trials: int = 3,
    sigma_case: float = 1.0,
    sigma_inter: float = 0.7,
    abstention: float = 0.0,
    alpha: float = 0.05,
    m: int = 1,
    reps: int = 400,
    seed: int = 0,
) -> dict[str, float]:
    """Monte Carlo power under a logit-normal model with repeated trials and abstention.

    Case i, condition c: P(detect | decisive) = expit(mu_c + u_i + v_ic), u_i ~ N(0, sigma_case)
    shared by both conditions (this is what pairing exploits), v_ic ~ N(0, sigma_inter).
    Each trial abstains with probability ``abstention`` (abstention is not detection), so the
    reported effect is attenuated to (1 - abstention) * delta. ``delta`` is the population
    difference in decisive detection rate. Test: two-sided paired t-test on per-case means at
    alpha/m (first Holm step; a lower bound for Holm)."""
    rng = np.random.default_rng(seed)
    big = rng.normal(size=(20000, 3))

    def rate(mu: float) -> float:
        return float(sps.logistic.cdf(mu + sigma_case * big[:, 0] + sigma_inter * big[:, 1]).mean())

    def solve(target: float) -> float:
        lo, hi = -12.0, 12.0
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if rate(mid) < target else (lo, mid)
        return (lo + hi) / 2

    if not 0 < base_rate + delta < 1:
        return {"power": float("nan"), "reported_effect": float("nan")}
    mu_b, mu_a = solve(base_rate), solve(base_rate + delta)
    u = rng.normal(scale=sigma_case, size=(reps, n_pairs, 1))
    p_a = sps.logistic.cdf(mu_a + u + rng.normal(scale=sigma_inter, size=(reps, n_pairs, 1)))
    p_b = sps.logistic.cdf(mu_b + u + rng.normal(scale=sigma_inter, size=(reps, n_pairs, 1)))
    shape = (reps, n_pairs, trials)
    xa = (rng.random(shape) < p_a) & (rng.random(shape) >= abstention)
    xb = (rng.random(shape) < p_b) & (rng.random(shape) >= abstention)
    d = xa.mean(axis=2) - xb.mean(axis=2)
    sd = d.std(axis=1, ddof=1)
    t = d.mean(axis=1) / np.where(sd > 0, sd, np.inf) * np.sqrt(n_pairs)
    p = 2 * sps.t.sf(np.abs(t), n_pairs - 1)
    return {
        "power": round(float((p < alpha / m).mean()), 3),
        "reported_effect": round(float(d.mean()), 4),
        "sd_case_difference": round(float(sd.mean()), 4),
    }


def power_table(
    sd_values: dict[str, float],
    sizes: tuple[int, ...] = POWER_SIZES,
    effects: tuple[float, ...] = POWER_EFFECTS,
    corrupted_share: float = 0.5,
    alpha: float = 0.05,
    m_values: tuple[int, ...] = (9, 3, 1),
) -> list[dict[str, Any]]:
    """Normal-approximation power for each (sd scenario, total N, effect, family size m).

    Detection rates are computed on corrupted cases only, so the number of pairs is
    corrupted_share * N; a single domain has a quarter of that."""
    rows = []
    for scen, sd in sd_values.items():
        for n in sizes:
            pairs = round(n * corrupted_share)
            for m in m_values:
                row: dict[str, Any] = {
                    "scenario": scen,
                    "sd_diff": round(sd, 3),
                    "n_total": n,
                    "n_pairs": pairs,
                    "m": m,
                }
                for e in effects:
                    row[f"power_{round(e * 100)}pp"] = round(power_paired_normal(e, sd, pairs, alpha, m), 3)
                    row[f"domain_power_{round(e * 100)}pp"] = round(
                        power_paired_normal(e, sd, pairs // 4, alpha, m * 4), 3
                    )
                row["mde_80"] = round(mde_paired_normal(sd, pairs, alpha, m), 3)
                rows.append(row)
    return rows


SENSITIVITY_SD = {"low (0.25)": 0.25, "central (0.35)": 0.35, "high (0.45)": 0.45, "very high (0.55)": 0.55}
MC_SCENARIOS = (
    {"name": "T=3, no abstention", "trials": 3, "abstention": 0.0},
    {"name": "T=1, no abstention", "trials": 1, "abstention": 0.0},
    {"name": "T=5, no abstention", "trials": 5, "abstention": 0.0},
    {"name": "T=3, 10% abstention", "trials": 3, "abstention": 0.10},
    {"name": "T=3, 25% abstention", "trials": 3, "abstention": 0.25},
)


def power_analysis(
    decisions: pd.DataFrame, config: dict[str, Any], reps: int = 400, seed: int = 20261202
) -> dict[str, Any]:
    """Power analysis calibrated from a SIMULATED run plus an explicit sensitivity range."""
    d = decisions[decisions["is_primary"] | decisions["condition_key"].str.contains(r"\[")]
    comps = config.get("comparisons", [])
    cal = calibrate_from_decisions(d, comps)
    m_full = len(comps)
    calibrated: dict[str, float] = {}
    for cid, c in cal["comparisons"].items():
        if cid in ("D_vs_A", "D5_vs_B"):
            calibrated[f"calibrated {cid} (T=3)"] = sd_for_trials(c["sigma_between"], c["sigma_within"], 3)
    sd_values = {**calibrated, **SENSITIVITY_SD}
    table = power_table(sd_values, m_values=(m_full, 3, 1))
    trials_effect = []
    for cid in ("D_vs_A", "D5_vs_B"):
        if cid in cal["comparisons"]:
            c = cal["comparisons"][cid]
            for t in (1, 3, 5, 10):
                sd = sd_for_trials(c["sigma_between"], c["sigma_within"], t)
                trials_effect.append(
                    {
                        "comparison": cid,
                        "trials": t,
                        "sd_diff": round(sd, 3),
                        "power_10pp_n400": round(power_paired_normal(0.10, sd, 200, 0.05, m_full), 3),
                        "mde_80_n400": round(mde_paired_normal(sd, 200, 0.05, m_full), 3),
                    }
                )
    mc = []
    for k, sc in enumerate(MC_SCENARIOS):
        for n in POWER_SIZES:
            for e in POWER_EFFECTS:
                r = simulate_power(
                    e,
                    n // 2,
                    trials=int(str(sc["trials"])),
                    abstention=float(str(sc["abstention"])),
                    m=m_full,
                    reps=reps,
                    seed=seed + k * 1000 + n + int(e * 100),
                )
                mc.append({"scenario": sc["name"], "n_total": n, "effect": e, **r})
    allocation = []
    for n in POWER_SIZES:
        for dev_share in (0.2, 0.3, 0.4):
            conf_pairs = round(n * (1 - dev_share) / 2)
            allocation.append(
                {
                    "n_total": n,
                    "development_share": dev_share,
                    "n_development": round(n * dev_share),
                    "n_confirmatory": n - round(n * dev_share),
                    "confirmatory_pairs": conf_pairs,
                    "power_10pp_central_m3": round(power_paired_normal(0.10, 0.35, conf_pairs, 0.05, 3), 3),
                    f"power_10pp_central_m{m_full}": round(
                        power_paired_normal(0.10, 0.35, conf_pairs, 0.05, m_full), 3
                    ),
                    "mde_80_central_m3": round(mde_paired_normal(0.35, conf_pairs, 0.05, 3), 3),
                }
            )
    return {
        "status": "planning aid; SIMULATED calibration; final N requires founder approval",
        "calibration_source": "experiment_001 mock decisions (dataset 0.1.0-pilot, evaluation split, SIMULATED)",
        "calibration": cal,
        "family_sizes": {"current_family": m_full, "reduced_confirmatory_family": 3, "single_primary": 1},
        "method": {
            "unit": "corrupted case (EDR is defined on corrupted cases only: pairs = N/2 at a 50/50 design)",
            "test": "two-sided paired test on per-case mean differences over trials",
            "multiplicity": "alpha/m = first Holm step; lower bound on each Holm-adjusted comparison's power",
            "domain": "single-domain power uses N/8 pairs and alpha/(4m) (four domains tested separately)",
            "trials": "sd_diff(T) = sqrt(sigma_between^2 + sigma_within^2 / T) from the calibration run",
            "abstention": "Monte Carlo: abstention is not detection, so the reported effect shrinks to (1-a)*delta",
            "monte_carlo": "logit-normal case effects (sigma_case=1.0, sigma_inter=0.7), base detection 0.6, "
            f"{reps} replicates per cell, paired t-test at alpha/m",
        },
        "sd_scenarios": {k: round(v, 3) for k, v in sd_values.items()},
        "table": table,
        "trials_effect": trials_effect,
        "monte_carlo": mc,
        "allocation": allocation,
    }
