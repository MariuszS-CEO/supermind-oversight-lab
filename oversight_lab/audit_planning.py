"""Planning calculations for the proposed Phase 1.4 F5 acceptance margins (PLANNING ONLY).

Closed-form normal approximations for the Mann-Whitney AUC under a pair-cluster design effect.
Nothing here reads, draws or allocates acceptance data; it does not freeze any margin.

Research direction and proposed frameworks: Mariusz Swita. Copyright (c) 2026 Mariusz Swita.
"""

from __future__ import annotations

import math
from typing import Any

from scipy.stats import norm

STATUS = "PROPOSED, NOT FROZEN, awaiting founder decision F5"
Z90 = float(norm.ppf(0.95))
Z95 = float(norm.ppf(0.975))


def se0(n: int) -> float:
    """Null SE of AUC for n independent, balanced cases."""
    if n < 2:
        raise ValueError("n must be at least 2")
    h = n / 2
    return math.sqrt((n + 1) / (12 * h * h))


def half_width(n: int, de: float, z: float = Z90) -> float:
    return z * math.sqrt(de) * se0(n)


def p_pass(theta: float, n: int, de: float, margin: float = 0.05, z: float = Z90) -> float:
    """P(the z-level CI lies inside [0.5 - margin, 0.5 + margin]) when the true AUC is theta."""
    s = math.sqrt(de) * se0(n)
    if z * s >= margin:
        return 0.0
    d = theta - 0.5
    return max(0.0, float(norm.cdf((margin - z * s - d) / s) - norm.cdf((-margin + z * s - d) / s)))


def p_joint(theta: float, n: int, de: float, k: int, margin: float = 0.05, z: float = Z90) -> float:
    """Independence product over k tests (pessimistic: real tests are positively correlated)."""
    return p_pass(theta, n, de, margin, z) ** k


def n_required(
    theta: float, de: float, target: float, *, k: int = 1, margin: float = 0.05, z: float = Z90, step: int = 8
) -> int | None:
    """Smallest even n (searched on a grid) with joint pass probability at least target."""
    n = step
    while n <= 2_000_000:
        if p_joint(theta, n, de, k, margin, z) >= target:
            return n
        n += step if n < 2000 else (40 if n < 20000 else 400)
    return None


def outcome(ci90: tuple[float, float], ci95: tuple[float, float], margin: float = 0.05) -> str:
    """Proposed per-test outcome rule (section 9.5 of the approved plan)."""
    lo, hi = 0.5 - margin, 0.5 + margin
    inside = lo <= ci90[0] and ci90[1] <= hi
    excludes = ci95[0] > 0.5 or ci95[1] < 0.5
    if inside and not excludes:
        return "pass"
    if inside and excludes:
        return "pass with detectable sub-margin signal"
    if excludes and not inside:
        return "fail"
    return "inconclusive"


def audit_decision(mandatory: list[str], secondary: list[str]) -> str:
    """PASS only if every mandatory test passes (either pass label) and no secondary test fails."""
    if any(o == "fail" for o in mandatory):
        return "FAIL"
    ok = {"pass", "pass with detectable sub-margin signal"}
    if all(o in ok for o in mandatory) and not any(o == "fail" for o in secondary):
        return "PASS"
    return "NOT PASS (inconclusive)"


def planning_tables() -> dict[str, Any]:
    r = lambda x: round(x, 4)  # noqa: E731
    out: dict[str, Any] = {"status": STATUS, "label": "PLANNING COMPUTATION - not an audit result"}
    out["half_widths_90"] = {
        f"n={n},DE={de}": r(half_width(n, de)) for n in (400, 1600, 6000, 24000) for de in (0.5, 0.9, 1.0)
    }
    out["one_3_size"] = {
        f"{name},DE={de},theta={t}": r(p_joint(t, n, de, k))
        for name, n, k in (("pooled_single", 1600, 1), ("per_domain_single", 400, 1), ("pooled_all19", 1600, 19))
        for de in (0.5, 1.0)
        for t in (0.50, 0.52, 0.53)
    }
    out["option_A_per_domain_12"] = {f"theta={t}": r(p_joint(t, 6000, 0.9, 12)) for t in (0.50, 0.52, 0.53, 0.54)}
    out["option_A_pooled_20"] = {f"theta={t}": r(p_joint(t, 24000, 0.9, 20)) for t in (0.50, 0.52, 0.53, 0.54)}
    out["option_B_per_domain_12_widened"] = {
        f"n_per_domain={n},theta={t}": r(p_joint(t, n, 0.9, 12, margin=0.08))
        for n in (1600, 6000)
        for t in (0.52, 0.56)
    }
    out["n_required_per_domain_12_tests"] = {
        f"margin={m},DE={de},theta={t},target={g}": n_required(t, de, g, k=12, margin=m)
        for m in (0.05, 0.08)
        for de in (0.9, 1.0)
        for t in (0.50, 0.52, 0.53)
        for g in (0.8, 0.9)
    }
    return out
