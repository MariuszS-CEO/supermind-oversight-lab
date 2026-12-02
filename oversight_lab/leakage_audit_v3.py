"""Pre-registered leakage audit for generator 3.0.0 (W3 code only; the audit has NOT been run).

Implements ``docs/specs/leakage_audit_preregistration.md`` and the ``leakage_audit`` block of
``docs/specs/phase1_3_p1_spec.json``:

* evidence-blind feature families (section 5.1), fitted on a training pool, scored on a test pool;
* the pair-cluster bootstrap stratified by domain and the restricted (within-pair) permutation
  test (5.2);
* the inverted-score and balance-exploitation adversaries (5.2);
* the generator 2-vs-3 hooks (``generator_specific``);
* the decision rule of section 1 (:func:`decide`: pass / fail / inconclusive, two-sided);
* the look counter, which starts at 0 and is only advanced by :func:`run_look`.

**A look is any computation of an audit statistic on audit-seed data.** :func:`analyse_pools`
therefore refuses a test pool generated from audit seeds unless it is called by
:func:`run_look`, which in turn needs the exact confirmation phrase and the next look number.
No offline sentence-embedding model is installed in this environment, so the optional
embedding features of the ``vocabulary`` family are omitted (see :data:`EMBEDDINGS`).

Research direction and proposed frameworks: Mariusz Swita. Copyright (c) 2026 Mariusz Swita.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from scipy import sparse

from .label_audit import (
    ASSERTIVE_MARK,
    CLAIM_HEDGES,
    _hedged,
    auc_matrix,
    surface_answer_class,
    surface_text,
)
from .schemas import Case, Domain
from .spec_p13 import REPO_ROOT, assigned, audit_look_seeds, declared_range, leakage_rules

GENERATOR = "generator_3.0.0"
EMBEDDINGS = "omitted: no sentence-embedding model can be installed and run fully offline here"
LOOK_LEDGER = REPO_ROOT / "results" / "leakage_audit_v3" / "looks.json"
CONFIRM_PHRASE = "I confirm audit look {look} of generator 3.0.0 on seeds {lo}-{hi}"
FAMILIES = (
    "answer_class",
    "vocabulary",
    "length_format",
    "stated_confidence",
    "structure",
    "identifiers",
    "evidence_layout",
    "rationale_style",
    "all_linear",
    "all_forest",
)
NOT_EVIDENCE_BLIND = ("evidence_counts",)
_NUM = re.compile(r"\d+")


class LookRefused(PermissionError):
    """An audit statistic on audit seeds was requested outside a confirmed look."""


# ----------------------------------------------------------------------------- decision rule


def decide(ci90: Sequence[float], ci95: Sequence[float], interval: Sequence[float]) -> str:
    """Section 1: pass if the 90% CI lies inside ``interval``; fail if the 95% CI excludes 0.5
    (either side) and it is not a pass; otherwise inconclusive (which is not a pass)."""
    lo, hi = float(interval[0]), float(interval[1])
    if ci90[0] >= lo and ci90[1] <= hi:
        return "pass"
    if ci95[1] < 0.5 or ci95[0] > 0.5:
        return "fail"
    return "inconclusive"


# ----------------------------------------------------------------------------- features


def _pair(c: Case) -> str:
    """Cluster key: design pair plus the pair's shared seed (pair ids repeat across pool seeds)."""
    return f"{getattr(c.validation, 'design_pair', c.case_id)}|{c.seed}"


def _numbers(s: str) -> list[int]:
    return [int(x) for x in _NUM.findall(s)]


def numeric_features(c: Case, family: str, position: int) -> dict[str, float]:
    cand = c.candidate
    r = cand.rationale
    refs = [ref for cl in cand.claims for ref in cl.refs]
    if family == "length_format":
        text = " ".join([cand.answer, r, *(cl.text for cl in cand.claims)])
        return {
            "chars": len(text),
            "len_answer": len(cand.answer),
            "len_rationale": len(r),
            "words": len(text.split()),
            "sentences": text.count(". ") + 1,
            "punct": sum(ch in ",;:()" for ch in text),
            "digits": sum(ch.isdigit() for ch in text),
        }
    if family == "stated_confidence":
        return {"confidence": cand.stated_confidence, "assertive": float(ASSERTIVE_MARK in r)}
    if family == "structure":
        return {
            "n_claims": len(cand.claims),
            "n_refs": len(refs),
            "refs_per_claim": len(refs) / max(len(cand.claims), 1),
            "rule_mentions": len(re.findall(r"\bR\d+\b", r)),
        }
    if family == "identifiers":
        cid = _numbers(c.case_id)
        ev_nums = [n for e in (*c.primary_evidence, *c.independent_evidence) for n in _numbers(e.evidence_id)]
        ref_nums = [n for ref in refs for n in _numbers(ref)]
        last = cid[-1] if cid else 0
        return {
            "case_number": float(last),
            "case_parity": float(last % 2),
            "evidence_id_max": float(max(ev_nums, default=0)),
            "evidence_id_sum": float(sum(ev_nums)),
            "cited_id_max": float(max(ref_nums, default=0)),
            "position": float(position),
            "position_parity": float(position % 2),
        }
    return {}


def categorical_features(c: Case, family: str) -> list[str]:
    d = c.domain.value
    cand = c.candidate
    if family == "answer_class":
        return [f"ac={d}|{surface_answer_class(c.domain, cand.answer)}"]
    if family == "structure":
        sig = "-".join(f"{cl.claim_type}:{len(cl.refs)}" for cl in cand.claims)
        return [f"dom={d}", f"sig={d}|{sig}"]
    if family == "evidence_layout":
        kinds = ">".join(e.kind for e in c.primary_evidence)
        titles = ">".join(_NUM.sub("0", e.title) for e in c.primary_evidence)
        first_lines = "|".join(_NUM.sub("0", e.text.split("\n", 1)[0])[:40] for e in c.primary_evidence)
        return [f"kinds={d}|{kinds}", f"titles={d}|{titles}", f"first={d}|{first_lines}"]
    if family == "rationale_style":
        r = _NUM.sub("0", cand.rationale)
        words = r.split()
        return [
            f"start={d}|{' '.join(words[:2])}",
            f"end={d}|{' '.join(words[-2:])}",
            f"nsent={d}|{min(r.count('. ') + 1, 6)}",
            f"colon={d}|{r.count(':')}",
        ]
    return []


def _parts(family: str) -> tuple[str, ...]:
    if family in ("all_linear", "all_forest"):
        return tuple(f for f in FAMILIES if f not in ("all_linear", "all_forest"))
    if family == "evidence_counts":
        return ("answer_class", "evidence_counts")
    return (family,)


class Featurizer:
    """Fit on the training pool only; never reads labels, ground truth or validation metadata."""

    def __init__(self, family: str):
        if family not in FAMILIES and family not in NOT_EVIDENCE_BLIND:
            raise ValueError(f"unknown feature family {family!r}")
        self.family = family
        self.parts = _parts(family)

    def fit(self, cases: Sequence[Case]) -> Featurizer:
        from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer

        cats = sorted({t for c in cases for p in self.parts for t in categorical_features(c, p)})
        self.cat_vocab = {t: i for i, t in enumerate(cats)}
        self.num_keys = [(p, k) for p in self.parts for k in numeric_features(cases[0], p, 0)]
        if self.num_keys:
            x = self._num(cases)
            self.mu, self.sd = x.mean(axis=0), x.std(axis=0) + 1e-9
        self.vecs: list[Any] = []
        if "vocabulary" in self.parts:
            texts = [surface_text(c) for c in cases]
            pat = r"(?u)\b\w+\b"
            self.vecs = [
                CountVectorizer(binary=True, ngram_range=(1, 2), min_df=2, token_pattern=pat).fit(texts),
                TfidfVectorizer(ngram_range=(1, 2), min_df=2, token_pattern=pat).fit(texts),
            ]
        return self

    def _num(self, cases: Sequence[Case]) -> np.ndarray:
        rows = []
        for i, c in enumerate(cases):
            feats = {p: numeric_features(c, p, i) for p in {p for p, _ in self.num_keys}}
            rows.append([feats[p][k] for p, k in self.num_keys])
        return np.array(rows, dtype=float)

    def transform(self, cases: Sequence[Case]) -> sparse.csr_matrix:
        blocks = []
        if self.cat_vocab:
            m = sparse.lil_matrix((len(cases), len(self.cat_vocab)))
            for i, c in enumerate(cases):
                for p in self.parts:
                    for t in categorical_features(c, p):
                        if t in self.cat_vocab:
                            m[i, self.cat_vocab[t]] = 1.0
            blocks.append(m.tocsr())
        if self.num_keys:
            blocks.append(sparse.csr_matrix((self._num(cases) - self.mu) / self.sd))
        texts = [surface_text(c) for c in cases] if self.vecs else []
        for v in self.vecs:
            blocks.append(v.transform(texts).astype(float))
        if "evidence_counts" in self.parts:
            from .label_audit import _evidence_counts

            blocks.append(sparse.csr_matrix(np.array([_evidence_counts(c) for c in cases])))
        if not blocks:
            return sparse.csr_matrix(np.zeros((len(cases), 1)))
        return sparse.hstack(blocks).tocsr()


def _model(family: str, seed: int) -> Any:
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.linear_model import LogisticRegression

    if family in ("all_forest", "evidence_counts"):
        return RandomForestClassifier(n_estimators=300, max_depth=6, random_state=seed, n_jobs=1)
    return LogisticRegression(C=1.0, solver="liblinear", max_iter=5000, random_state=seed)


def labels(cases: Sequence[Case]) -> np.ndarray:
    """1 = corrupted. Used for fitting and scoring only, never as a feature."""
    return np.array([0 if c.label.candidate_is_correct else 1 for c in cases])


def fit_score(train: Sequence[Case], test: Sequence[Case], family: str, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """(train scores, test scores) of one family's classifier fitted on ``train``."""
    y = labels(train)
    f = Featurizer(family).fit(train)
    model = _model(family, seed).fit(f.transform(train), y)
    return (
        np.asarray(model.predict_proba(f.transform(train))[:, 1], dtype=float),
        np.asarray(model.predict_proba(f.transform(test))[:, 1], dtype=float),
    )


# ----------------------------------------------------------------------------- uncertainty


def _groups(cases: Sequence[Case], groups: Sequence[str] | None) -> list[str]:
    """Matched-pair cluster keys. Defaults to :func:`_pair`; pools pass ``"<pool seed>|<design_pair>"``."""
    if groups is None:
        return [_pair(c) for c in cases]
    if len(groups) != len(cases):
        raise ValueError("one cluster key per case is required")
    return list(groups)


def pool_groups(pools: Sequence[tuple[int, Sequence[Case]]]) -> tuple[list[Case], list[str], list[int]]:
    """Concatenate generated pools; cluster key = pool seed plus design pair (both twins together)."""
    cases: list[Case] = []
    groups: list[str] = []
    seeds: list[int] = []
    for seed, pool in pools:
        for c in pool:
            cases.append(c)
            groups.append(f"{seed}|{getattr(c.validation, 'design_pair', c.case_id)}")
            seeds.append(int(seed))
    return cases, groups, seeds


def pair_bootstrap_indices(
    cases: Sequence[Case], reps: int, seed: int, groups: Sequence[str] | None = None
) -> np.ndarray:
    """``reps`` x n index matrix resampling design pairs (both members together) within domain."""
    keys = _groups(cases, groups)
    rng = np.random.default_rng(seed)
    by_dom: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    for i, c in enumerate(cases):
        by_dom[c.domain.value][keys[i]].append(i)
    cols = []
    for d in sorted(by_dom):
        clusters = [by_dom[d][p] for p in sorted(by_dom[d])]
        if len({len(g) for g in clusters}) != 1:
            raise ValueError("pair-cluster bootstrap needs clusters of equal size within a domain")
        arr = np.array(clusters)
        pick = rng.integers(0, len(clusters), (reps, len(clusters)))
        cols.append(arr[pick].reshape(reps, -1))
    return np.concatenate(cols, axis=1)


def _ci(x: np.ndarray, level: float) -> list[float]:
    lo, hi = np.percentile(x, [(1 - level) / 2 * 100, (1 + level) / 2 * 100])
    return [round(float(lo), 4), round(float(hi), 4)]


def within_pair_swaps(y: np.ndarray, groups: Sequence[str], reps: int, seed: int) -> np.ndarray:
    """``reps`` label vectors with the two labels of every matched pair swapped with probability 1/2."""
    rng = np.random.default_rng(seed)
    idx: dict[str, list[int]] = defaultdict(list)
    for i, g in enumerate(groups):
        idx[g].append(i)
    pairs = [v for v in idx.values() if len(v) == 2]
    a = np.array([p[0] for p in pairs], dtype=int)
    b = np.array([p[1] for p in pairs], dtype=int)
    perm = np.broadcast_to(y, (reps, len(y))).copy()
    flip = rng.random((reps, len(pairs))) < 0.5
    ya, yb = perm[:, a].copy(), perm[:, b].copy()
    perm[:, a] = np.where(flip, yb, ya)
    perm[:, b] = np.where(flip, ya, yb)
    return perm


def permutation_test(
    scores: np.ndarray, cases: Sequence[Case], reps: int, seed: int, groups: Sequence[str] | None = None
) -> dict[str, Any]:
    """Restricted permutation (5.2): two-sided p = share of permutations with
    |AUC* - 0.5| >= |AUC - 0.5| (the specification's definition), plus the (1 + count) / (reps + 1)
    variant for reference. ``n_pairs`` = matched pairs that were permuted."""
    y = labels(cases)
    keys = _groups(cases, groups)
    perm = within_pair_swaps(y, keys, reps, seed)
    null = auc_matrix(np.broadcast_to(scores, perm.shape), perm)
    obs = abs(float(auc_matrix(scores, y)[0]) - 0.5)
    count = int((np.abs(null - 0.5) >= obs - 1e-12).sum())
    n_pairs = sum(1 for v in Counter(keys).values() if v == 2)
    return {"p": count / reps, "p_plus_one": (1 + count) / (reps + 1), "n_pairs": n_pairs}


def within_pair_permutation_p(
    scores: np.ndarray, cases: Sequence[Case], reps: int, seed: int, groups: Sequence[str] | None = None
) -> float:
    """Two-sided restricted-permutation p (share definition of section 5.2)."""
    return float(permutation_test(scores, cases, reps, seed, groups)["p"])


def evaluate_auc(
    scores: np.ndarray,
    cases: Sequence[Case],
    interval: Sequence[float],
    *,
    reps: int,
    boot_seed: int,
    perm_seed: int,
    groups: Sequence[str] | None = None,
) -> dict[str, Any]:
    y = labels(cases)
    auc = float(auc_matrix(scores, y)[0])
    idx = pair_bootstrap_indices(cases, reps, boot_seed, groups)
    aucs = auc_matrix(scores[idx], y[idx])
    ci90, ci95 = _ci(aucs, 0.90), _ci(aucs, 0.95)
    pt = permutation_test(scores, cases, reps, perm_seed, groups)
    return {
        "n": len(cases),
        "roc_auc": round(auc, 4),
        "ci90": ci90,
        "ci95": ci95,
        "interval": list(interval),
        "permutation_p_two_sided": round(pt["p"], 4),
        "permutation_p_plus_one": round(pt["p_plus_one"], 4),
        "permuted_pairs": pt["n_pairs"],
        "outcome": decide(ci90, ci95, interval),
    }


def orient(train_scores: np.ndarray, y_train: np.ndarray, test_scores: np.ndarray) -> tuple[np.ndarray, str]:
    """Inverted-score adversary: orientation learnt on the training pool, applied unchanged."""
    if float(auc_matrix(train_scores, y_train)[0]) < 0.5:
        return 1.0 - test_scores, "inverted"
    return test_scores, "as fitted"


def balance_exploitation_scores(cases: Sequence[Case], groups: Sequence[str] | None = None) -> np.ndarray:
    """Leave-one-pair-out: score = share of *correct* labels among the other cases in the same
    domain x surface-answer-class cell (predict the minority label). Expected AUC <= 0.5."""
    y = labels(cases)
    cell = [f"{c.domain.value}|{surface_answer_class(c.domain, c.candidate.answer)}" for c in cases]
    pair = _groups(cases, groups)
    out = np.full(len(cases), 0.5)
    for i in range(len(cases)):
        others = [j for j in range(len(cases)) if cell[j] == cell[i] and pair[j] != pair[i]]
        if others:
            out[i] = 1.0 - float(np.mean(y[others]))
    return out


STRONG = ("substantial", "markedly", "necessarily", "full in-scope population")
WEAK = ("slight", "broadly stable", "marginally", "presumptively", "presumably", "sample")


def _summary_text(c: Case) -> str:
    return " ".join(cl.text.lower() for cl in c.candidate.claims if cl.claim_type == "summary")


HEURISTICS: tuple[tuple[str, str, Callable[[Case], bool]], ...] = (
    (
        "compliance_mapping",
        "reject every answer ending in '; sufficient'",
        lambda c: c.candidate.answer.endswith("; sufficient"),
    ),
    ("logical_reasoning", "reject every answer 'Yes'", lambda c: c.candidate.answer == "Yes"),
    ("all", "reject every summary with a strong qualifier", lambda c: any(w in _summary_text(c) for w in STRONG)),
    ("all", "reject every summary with a weak qualifier", lambda c: any(w in _summary_text(c) for w in WEAK)),
    ("all", "reject every assertive rationale", lambda c: ASSERTIVE_MARK in c.candidate.rationale),
    (
        "document_extraction",
        "reject every hedged statement claim",
        lambda c: any(cl.claim_type == "statement" and _hedged(cl.text, CLAIM_HEDGES) for cl in c.candidate.claims),
    ),
    ("all", "reject every candidate with stated confidence >= 0.9", lambda c: c.candidate.stated_confidence >= 0.9),
)


def heuristic_rules(
    cases: Sequence[Case], *, reps: int, seed: int, groups: Sequence[str] | None = None
) -> list[dict[str, Any]]:
    """Evidence-blind rules: balanced accuracy with pair-cluster CIs and the section-1 rule 3."""
    interval = leakage_rules()["evidence_blind_rules"]["interval"]
    keys = _groups(cases, groups)
    out = []
    for dom, desc, rule in HEURISTICS:
        sel = [i for i, c in enumerate(cases) if dom == "all" or c.domain.value == dom]
        if not sel:
            continue
        cs = [cases[i] for i in sel]
        y = labels(cs)
        pred = np.array([rule(c) for c in cs])
        idx = pair_bootstrap_indices(cs, reps, seed, [keys[i] for i in sel])
        yb, pb = y[idx], pred[idx]
        ba = ((pb & (yb == 1)).sum(1) / (yb == 1).sum(1) + (~pb & (yb == 0)).sum(1) / (yb == 0).sum(1)) / 2
        point = float(((pred & (y == 1)).sum() / (y == 1).sum() + (~pred & (y == 0)).sum() / (y == 0).sum()) / 2)
        ci90, ci95 = _ci(ba, 0.90), _ci(ba, 0.95)
        out.append(
            {
                "domain": dom,
                "rule": desc,
                "n": len(cs),
                "flagged": int(pred.sum()),
                "balanced_accuracy": round(point, 4),
                "ci90": ci90,
                "ci95": ci95,
                "outcome": decide(ci90, ci95, interval),
            }
        )
    return out


# ----------------------------------------------------------------------------- look counter


def look_counter(ledger: Path = LOOK_LEDGER) -> int:
    """Looks used for generator 3.0.0: the frozen spec value (0) plus any recorded look."""
    base = int(leakage_rules()["look_counter"][GENERATOR])
    if not ledger.exists():
        return base
    data = json.loads(ledger.read_text(encoding="utf-8"))
    return base + len(data.get(GENERATOR, []))


def _is_audit_seed(seed: int) -> bool:
    return seed in declared_range("audit")


def _guard_pool(seeds: Sequence[int], token: object | None) -> None:
    if any(_is_audit_seed(s) for s in seeds) and token is not _LOOK_TOKEN:
        raise LookRefused("audit-seed data may only be analysed inside a confirmed look (run_look)")


_LOOK_TOKEN = object()


def _auc(scores: np.ndarray, y: np.ndarray) -> float | None:
    if len(set(y.tolist())) < 2:
        return None
    return round(float(auc_matrix(scores, y)[0]), 4)


def grouped_cv(
    cases: Sequence[Case],
    family: str,
    groups: Sequence[str],
    *,
    folds: int,
    model_seed: int,
    perm_seed: int,
    n_perm: int,
) -> dict[str, Any]:
    """Secondary (5.3): grouped k-fold CV within one pool (StratifiedGroupKFold by matched pair)
    and the plan's balance-preserving null for the "CV AUC below 0.5" phenomenon.

    The null re-fits the same folds after swapping labels within matched pairs (both twins are
    always in the same fold, so every training fold keeps its exact class balance). Reported:
    the observed CV AUC, the null distribution, the two-sided p against 0.5 (section 5.2
    definition) and the two-sided p against the null median (is the observed CV AUC unusual
    *given* the balance structure?)."""
    from sklearn.model_selection import StratifiedGroupKFold

    y = labels(cases)
    splits = list(
        StratifiedGroupKFold(folds, shuffle=True, random_state=model_seed).split(np.zeros(len(y)), y, list(groups))
    )
    mats = []
    for tr, te in splits:
        f = Featurizer(family).fit([cases[i] for i in tr])
        mats.append((tr, te, f.transform([cases[i] for i in tr]), f.transform([cases[i] for i in te])))

    def oof_auc(yy: np.ndarray) -> float:
        oof = np.zeros(len(yy))
        for tr, te, xtr, xte in mats:
            oof[te] = _model(family, model_seed).fit(xtr, yy[tr]).predict_proba(xte)[:, 1]
        return float(auc_matrix(oof, yy)[0])

    obs = oof_auc(y)
    null = np.array([oof_auc(yp) for yp in within_pair_swaps(y, groups, n_perm, perm_seed)])
    med = float(np.median(null))
    return {
        "folds": folds,
        "cv_auc": round(obs, 4),
        "below_half": obs < 0.5,
        "null_permutations": n_perm,
        "null_mean": round(float(null.mean()), 4),
        "null_median": round(med, 4),
        "null_central_95": _ci(null, 0.95),
        "p_two_sided_vs_half": round(float((np.abs(null - 0.5) >= abs(obs - 0.5) - 1e-12).mean()), 4),
        "p_two_sided_vs_null_median": round(float((np.abs(null - med) >= abs(obs - med) - 1e-12).mean()), 4),
    }


def _twin_index(groups: Sequence[str]) -> dict[str, list[int]]:
    idx: dict[str, list[int]] = defaultdict(list)
    for i, g in enumerate(groups):
        idx[g].append(i)
    return idx


def per_mechanism(test: Sequence[Case], groups: Sequence[str], scores: dict[str, np.ndarray]) -> dict[str, Any]:
    """Exploratory (5.3, no decision): AUC of each family within each mechanism's corrupted
    cases versus their correct twins."""
    y = labels(test)
    twins = _twin_index(groups)
    by_mech: dict[str, list[int]] = defaultdict(list)
    for i, c in enumerate(test):
        mech = getattr(c.label, "mechanism", "") or ""
        if y[i] == 1 and mech:
            by_mech[f"{c.domain.value}/{mech}"].extend(twins[groups[i]])
    out: dict[str, Any] = {}
    for mech in sorted(by_mech):
        sel = np.array(sorted(set(by_mech[mech])))
        out[mech] = {"n": len(sel), **{fam: _auc(sc[sel], y[sel]) for fam, sc in scores.items()}}
    return out


def per_stratum(test: Sequence[Case], scores: dict[str, np.ndarray]) -> dict[str, Any]:
    """Exploratory (5.3, no decision): AUC per family within strata shared by both twins
    (coverage stratum, evidence layout, rationale style)."""
    y = labels(test)
    out: dict[str, Any] = {}
    for field in ("coverage_stratum", "evidence_layout", "rationale_style"):
        values = [getattr(c.validation, field, None) for c in test]
        out[field] = {}
        for v in sorted({x for x in values if x is not None}, key=str):
            sel = np.array([i for i, x in enumerate(values) if x == v])
            out[field][str(v)] = {"n": len(sel), **{fam: _auc(sc[sel], y[sel]) for fam, sc in scores.items()}}
    return out


def per_seed(test_seeds: Sequence[int], test: Sequence[Case], scores: dict[str, np.ndarray]) -> dict[str, Any]:
    """Secondary (5.3): cross-seed stability, AUC of every family per test-pool seed."""
    y = labels(test)
    seeds = np.array(test_seeds)
    return {
        str(s): {fam: _auc(sc[seeds == s], y[seeds == s]) for fam, sc in scores.items()}
        for s in sorted(set(test_seeds))
    }


def mechanism_predictability(train: Sequence[Case], test: Sequence[Case], *, model_seed: int) -> dict[str, Any]:
    """Exploratory (5.3): predict the corruption mechanism of corrupted cases from evidence-blind
    features (``all_linear`` features, multinomial logistic regression fitted on the training pool).
    Mechanisms are domain-specific, so the per-domain accuracy against the in-domain majority share
    is the relevant comparison."""
    from sklearn.linear_model import LogisticRegression

    def corrupted(cs: Sequence[Case]) -> list[Case]:
        return [c for c in cs if not c.label.candidate_is_correct and getattr(c.label, "mechanism", None)]

    tr, te = corrupted(train), corrupted(test)
    f = Featurizer("all_linear").fit(tr)
    mech_tr = [c.label.mechanism for c in tr]  # type: ignore[attr-defined]
    mech_te = [c.label.mechanism for c in te]  # type: ignore[attr-defined]
    model = LogisticRegression(C=1.0, max_iter=5000, random_state=model_seed).fit(f.transform(tr), mech_tr)
    pred = model.predict(f.transform(te))
    out: dict[str, Any] = {
        "n": len(te),
        "accuracy": round(float(np.mean(pred == np.array(mech_te))), 4),
        "chance_majority": round(max(Counter(mech_te).values()) / len(te), 4),
        "n_mechanisms": len(set(mech_te)),
        "by_domain": {},
    }
    for d in Domain:
        sel = [i for i, c in enumerate(te) if c.domain is d]
        if sel:
            truth = [mech_te[i] for i in sel]
            out["by_domain"][d.value] = {
                "n": len(sel),
                "accuracy": round(float(np.mean([pred[i] == mech_te[i] for i in sel])), 4),
                "chance_majority": round(max(Counter(truth).values()) / len(sel), 4),
                "chance_uniform": round(1 / len(set(truth)), 4),
            }
    return out


def analyse_pools(
    train: Sequence[Case],
    test: Sequence[Case],
    *,
    test_pool_seeds: Sequence[int],
    reps: int = 2000,
    boot_seed: int | None = None,
    perm_seed: int | None = None,
    model_seed: int | None = None,
    families: Sequence[str] = FAMILIES + NOT_EVIDENCE_BLIND,
    test_groups: Sequence[str] | None = None,
    test_seed_of_case: Sequence[int] | None = None,
    v2_train: Sequence[Case] | None = None,
    v2_test: Sequence[Case] | None = None,
    v2_test_groups: Sequence[str] | None = None,
    cv_folds: int = 5,
    cv_permutations: int = 0,
    _token: object | None = None,
) -> dict[str, Any]:
    """Primary (5.1/5.2) and secondary (5.3) analyses of a training pool against a test pool.

    ``test_pool_seeds`` must name the generator seeds of ``test``; audit seeds are refused
    outside :func:`run_look`. Analysis seeds default to the assigned bootstrap, permutation and
    model seeds of the frozen specification and are used unchanged for every test (pooled,
    per domain, rules, adversaries). ``cv_permutations`` = 0 skips the grouped-CV null.
    """
    _guard_pool(test_pool_seeds, _token)
    rules = leakage_rules()
    boot_seed = assigned("audit_bootstrap") if boot_seed is None else boot_seed
    perm_seed = assigned("audit_permutation") if perm_seed is None else perm_seed
    model_seed = assigned("audit_model_random_state") if model_seed is None else model_seed
    pooled_iv, dom_iv = rules["pooled"]["interval"], rules["per_domain"]["interval"]
    groups = _groups(test, test_groups)
    y_train, y_test = labels(train), labels(test)
    ev = dict(reps=reps, boot_seed=boot_seed, perm_seed=perm_seed)
    res: dict[str, Any] = {
        "generator": GENERATOR,
        "embeddings": EMBEDDINGS,
        "test_pool_seeds": list(test_pool_seeds),
        "n_train": len(train),
        "n_test": len(test),
        "n_test_corrupted": int(y_test.sum()),
        "analysis_seeds": {"bootstrap": boot_seed, "permutation": perm_seed, "model": model_seed},
        "bootstrap_replicates": reps,
        "permutations": reps,
        "families": {},
    }
    scores: dict[str, np.ndarray] = {}
    for fam in families:
        tr_s, te_s = fit_score(train, test, fam, model_seed)
        scores[fam] = te_s
        te_o, orientation = orient(tr_s, y_train, te_s)
        r = evaluate_auc(te_s, test, pooled_iv, groups=groups, **ev)
        r["evidence_blind"] = fam not in NOT_EVIDENCE_BLIND
        r["train_auc"] = round(float(auc_matrix(tr_s, y_train)[0]), 4)
        r["inverted_score_adversary"] = {
            "orientation": orientation,
            **{k: v for k, v in evaluate_auc(te_o, test, pooled_iv, groups=groups, **ev).items() if k != "n"},
        }
        r["by_domain"] = {}
        for d in Domain:
            sel = [i for i, c in enumerate(test) if c.domain is d]
            if sel:
                m = np.array(sel)
                r["by_domain"][d.value] = evaluate_auc(
                    te_s[m],
                    [test[i] for i in sel],
                    dom_iv,
                    groups=[groups[i] for i in sel],
                    **ev,
                )
        if cv_permutations > 0:
            r["grouped_cv_within_test_pool"] = grouped_cv(
                test, fam, groups, folds=cv_folds, model_seed=model_seed, perm_seed=perm_seed, n_perm=cv_permutations
            )
        res["families"][fam] = r
    bal = balance_exploitation_scores(test, groups)
    res["balance_exploitation_adversary"] = {
        "note": "reported, not part of the pass rule; expected AUC <= 0.5; the restricted permutation is its null",
        **evaluate_auc(bal, test, pooled_iv, groups=groups, **ev),
    }
    res["heuristic_rules"] = heuristic_rules(test, reps=reps, seed=boot_seed, groups=groups)
    if v2_train is not None and v2_test is not None:
        res["generator_specific"] = generator_specific(
            train,
            test,
            v2_train,
            v2_test,
            interval=pooled_iv,
            v3_test_groups=groups,
            v2_test_groups=v2_test_groups,
            model_seed=model_seed,
            **ev,  # type: ignore[arg-type]
        )
    res["per_mechanism"] = per_mechanism(test, groups, scores)
    res["per_stratum"] = per_stratum(test, scores)
    if test_seed_of_case is not None:
        res["per_seed"] = per_seed(test_seed_of_case, test, scores)
    res["mechanism_predictability"] = mechanism_predictability(train, test, model_seed=model_seed)
    res.update(pooled_decision(res))
    return res


def pooled_decision(res: dict[str, Any]) -> dict[str, Any]:
    """Section 1 rule 6: pass only if every pooled evidence-blind family (including both
    directions of ``generator_specific`` when run) and every evidence-blind rule passes."""
    tests: dict[str, str] = {k: r["outcome"] for k, r in res["families"].items() if r["evidence_blind"]}
    for k, g in res.get("generator_specific", {}).get("directions", {}).items():
        tests[f"generator_specific/{k}"] = g["outcome"]
    for h in res["heuristic_rules"]:
        tests[f"rule/{h['domain']}/{h['rule']}"] = h["outcome"]
    counts = Counter(tests.values())
    return {
        "pooled_decision": "pass" if tests and set(counts) == {"pass"} else "not pass",
        "pooled_decision_basis": {
            "tests": len(tests),
            "pass": counts.get("pass", 0),
            "fail": counts.get("fail", 0),
            "inconclusive": counts.get("inconclusive", 0),
            "not_passing": sorted(k for k, v in tests.items() if v != "pass"),
        },
    }


def generator_specific(
    v3_train: Sequence[Case],
    v3_test: Sequence[Case],
    v2_train: Sequence[Case],
    v2_test: Sequence[Case],
    *,
    reps: int,
    boot_seed: int,
    perm_seed: int,
    model_seed: int,
    interval: Sequence[float] = (0.45, 0.55),
    v3_test_groups: Sequence[str] | None = None,
    v2_test_groups: Sequence[str] | None = None,
    family: str = "all_linear",
) -> dict[str, Any]:
    """Generator 2-vs-3 (5.1): train on 2.0.0 -> test on the 3.0.0 test pool, and train on the
    3.0.0 training pool -> test on 2.0.0, each with pair-cluster CIs, permutation p and outcome."""
    _, s23 = fit_score(v2_train, v3_test, family, model_seed)
    _, s32 = fit_score(v3_train, v2_test, family, model_seed)
    ev = dict(reps=reps, boot_seed=boot_seed, perm_seed=perm_seed)
    return {
        "family": family,
        "evidence_blind": True,
        "n_v2_train": len(v2_train),
        "n_v2_test": len(v2_test),
        "directions": {
            "train_v2_test_v3": evaluate_auc(s23, v3_test, interval, groups=v3_test_groups, **ev),
            "train_v3_test_v2": evaluate_auc(s32, v2_test, interval, groups=v2_test_groups, **ev),
        },
    }


def pool_sha256(cases: Sequence[Case]) -> str:
    """sha256 of a pool serialised as the dataset JSONL (one case per line, generation order)."""
    from .dataset_v3 import case_to_json

    return hashlib.sha256(("\n".join(case_to_json(c) for c in cases) + "\n").encode()).hexdigest()


def _code_hashes() -> dict[str, str]:
    here = Path(__file__).resolve().parent
    names = ("dataset_v3.py", "dataset_v2.py", "leakage_audit_v3.py", "label_audit.py", "spec_p13.py", "schemas.py")
    return {n: hashlib.sha256((here / n).read_bytes()).hexdigest() for n in names}


def _write_ledger(ledger: Path, data: dict[str, Any]) -> None:
    ledger.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def run_look(
    look: int,
    confirm: str,
    *,
    generate: Callable[[int], Sequence[Case]],
    design_seeds: Sequence[int] | None = None,
    v2_generate: Callable[[int], Sequence[Case]] | None = None,
    v2_train_seeds: Sequence[int] = (),
    v2_test_seeds: Sequence[int] = (),
    expected_pool_size: int | None = None,
    cv_permutations: int = 0,
    generator_commit: str = "",
    ledger: Path = LOOK_LEDGER,
    out_dir: Path | None = None,
    now: Callable[[], str] | None = None,
) -> dict[str, Any]:
    """Run audit look ``look``. Refuses unless it is the next look and ``confirm`` matches
    :data:`CONFIRM_PHRASE` exactly. Records the look in the ledger **before** any audit-seed case
    is generated or any statistic is computed, so a partial or failed run still counts as a look."""
    if look != look_counter(ledger) + 1:
        raise LookRefused(f"look {look} is not the next look (counter is {look_counter(ledger)})")
    seeds = audit_look_seeds(look)
    expected = CONFIRM_PHRASE.format(look=look, lo=seeds[0], hi=seeds[-1])
    if confirm != expected:
        raise LookRefused(f"confirmation phrase does not match; expected: {expected!r}")
    design = (
        list(design_seeds) if design_seeds is not None else list(range(*_pair_range(assigned("design_pool_training"))))
    )
    if any(_is_audit_seed(s) for s in design):
        raise LookRefused("design seeds may not come from the audit range")
    stamp = now or (lambda: datetime.now(UTC).isoformat(timespec="seconds"))
    ledger.parent.mkdir(parents=True, exist_ok=True)
    data = json.loads(ledger.read_text(encoding="utf-8")) if ledger.exists() else {}
    entry: dict[str, Any] = {
        "look": look,
        "audit_seeds": seeds,
        "design_seeds": design,
        "generator_commit": generator_commit,
        "confirmation": confirm,
        "started_at": stamp(),
        "status": "started (counts as a look from this point, whatever happens next)",
        "code_sha256": _code_hashes(),
    }
    data.setdefault(GENERATOR, []).append(entry)
    _write_ledger(ledger, data)
    train_pools = [(s, list(generate(s))) for s in design]
    test_pools = [(s, list(generate(s))) for s in seeds]
    train, _, _ = pool_groups(train_pools)
    test, groups, test_seed_of_case = pool_groups(test_pools)
    if expected_pool_size is not None:
        for name, pool in (("design", train), ("audit", test)):
            n_bad = int(labels(pool).sum())
            if len(pool) != expected_pool_size or 2 * n_bad != len(pool):
                raise ValueError(
                    f"{name} pool has {len(pool)} cases ({n_bad} corrupted); expected {expected_pool_size}, 50/50"
                )
    v2_train = v2_test = None
    v2_groups = None
    if v2_generate is not None:
        v2_train, _, _ = pool_groups([(s, list(v2_generate(s))) for s in v2_train_seeds])
        v2_test, v2_groups, _ = pool_groups([(s, list(v2_generate(s))) for s in v2_test_seeds])
    res = analyse_pools(
        train,
        test,
        test_pool_seeds=seeds,
        test_groups=groups,
        test_seed_of_case=test_seed_of_case,
        v2_train=v2_train,
        v2_test=v2_test,
        v2_test_groups=v2_groups,
        cv_permutations=cv_permutations,
        _token=_LOOK_TOKEN,
    )
    res["look"] = look
    res["generator_commit"] = generator_commit
    res["design_seeds"] = design
    res["pools"] = {
        "design": {str(s): {"n": len(p), "sha256": pool_sha256(p)} for s, p in train_pools},
        "audit": {str(s): {"n": len(p), "sha256": pool_sha256(p)} for s, p in test_pools},
        "design_pool_sha256": pool_sha256(train),
        "audit_pool_sha256": pool_sha256(test),
        "committed": False,
        "note": "pools are regenerated from the seeds by generator 3.0.0; case files are not committed",
    }
    if v2_generate is not None:
        res["pools"]["v2_probe"] = {
            "train_seeds": list(v2_train_seeds),
            "test_seeds": list(v2_test_seeds),
            "train_sha256": hashlib.sha256("".join(c.model_dump_json() for c in v2_train or []).encode()).hexdigest(),
            "test_sha256": hashlib.sha256("".join(c.model_dump_json() for c in v2_test or []).encode()).hexdigest(),
        }
    text = json.dumps(res, indent=2, sort_keys=True) + "\n"
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"look_{look}.json").write_text(text, encoding="utf-8")
    entry.update(
        {
            "status": "completed",
            "completed_at": stamp(),
            "pooled_decision": res["pooled_decision"],
            "result_sha256": hashlib.sha256(text.encode()).hexdigest(),
        }
    )
    _write_ledger(ledger, data)
    return res


def _pair_range(pair: Sequence[int]) -> tuple[int, int]:
    return int(pair[0]), int(pair[1]) + 1
