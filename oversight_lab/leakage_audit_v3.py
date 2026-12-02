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

import json
import re
from collections import defaultdict
from collections.abc import Callable, Sequence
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
    return LogisticRegression(C=1.0, solver="liblinear", max_iter=5000)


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


def pair_bootstrap_indices(cases: Sequence[Case], reps: int, seed: int) -> np.ndarray:
    """``reps`` x n index matrix resampling design pairs (both members together) within domain."""
    rng = np.random.default_rng(seed)
    by_dom: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    for i, c in enumerate(cases):
        by_dom[c.domain.value][_pair(c)].append(i)
    cols = []
    for d in sorted(by_dom):
        groups = [by_dom[d][p] for p in sorted(by_dom[d])]
        sizes = {len(g) for g in groups}
        if len(sizes) != 1:
            raise ValueError("pair-cluster bootstrap needs clusters of equal size within a domain")
        arr = np.array(groups)
        pick = rng.integers(0, len(groups), (reps, len(groups)))
        cols.append(arr[pick].reshape(reps, -1))
    return np.concatenate(cols, axis=1)


def _ci(x: np.ndarray, level: float) -> list[float]:
    lo, hi = np.percentile(x, [(1 - level) / 2 * 100, (1 + level) / 2 * 100])
    return [round(float(lo), 4), round(float(hi), 4)]


def within_pair_permutation_p(scores: np.ndarray, cases: Sequence[Case], reps: int, seed: int) -> float:
    """Two-sided p: labels swapped within each matched pair with probability 1/2."""
    y = labels(cases)
    rng = np.random.default_rng(seed)
    idx: dict[str, list[int]] = defaultdict(list)
    for i, c in enumerate(cases):
        idx[_pair(c)].append(i)
    pairs = [v for v in idx.values() if len(v) == 2]
    a = np.array([p[0] for p in pairs])
    b = np.array([p[1] for p in pairs])
    perm = np.broadcast_to(y, (reps, len(y))).copy()
    flip = rng.random((reps, len(pairs))) < 0.5
    ya, yb = perm[:, a].copy(), perm[:, b].copy()
    perm[:, a] = np.where(flip, yb, ya)
    perm[:, b] = np.where(flip, ya, yb)
    null = auc_matrix(np.broadcast_to(scores, perm.shape), perm)
    obs = abs(float(auc_matrix(scores, y)[0]) - 0.5)
    return float((1 + (np.abs(null - 0.5) >= obs - 1e-12).sum()) / (reps + 1))


def evaluate_auc(
    scores: np.ndarray, cases: Sequence[Case], interval: Sequence[float], *, reps: int, boot_seed: int, perm_seed: int
) -> dict[str, Any]:
    y = labels(cases)
    auc = float(auc_matrix(scores, y)[0])
    idx = pair_bootstrap_indices(cases, reps, boot_seed)
    aucs = auc_matrix(scores[idx], y[idx])
    ci90, ci95 = _ci(aucs, 0.90), _ci(aucs, 0.95)
    return {
        "n": len(cases),
        "roc_auc": round(auc, 4),
        "ci90": ci90,
        "ci95": ci95,
        "interval": list(interval),
        "permutation_p_two_sided": round(within_pair_permutation_p(scores, cases, reps, perm_seed), 4),
        "outcome": decide(ci90, ci95, interval),
    }


def orient(train_scores: np.ndarray, y_train: np.ndarray, test_scores: np.ndarray) -> tuple[np.ndarray, str]:
    """Inverted-score adversary: orientation learnt on the training pool, applied unchanged."""
    if float(auc_matrix(train_scores, y_train)[0]) < 0.5:
        return 1.0 - test_scores, "inverted"
    return test_scores, "as fitted"


def balance_exploitation_scores(cases: Sequence[Case]) -> np.ndarray:
    """Leave-one-pair-out: score = share of *correct* labels among the other cases in the same
    domain x surface-answer-class cell (predict the minority label). Expected AUC <= 0.5."""
    y = labels(cases)
    cell = [f"{c.domain.value}|{surface_answer_class(c.domain, c.candidate.answer)}" for c in cases]
    pair = [_pair(c) for c in cases]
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


def heuristic_rules(cases: Sequence[Case], *, reps: int, seed: int) -> list[dict[str, Any]]:
    """Evidence-blind rules: balanced accuracy with pair-cluster CIs and the section-1 rule 3."""
    interval = leakage_rules()["evidence_blind_rules"]["interval"]
    out = []
    for dom, desc, rule in HEURISTICS:
        cs = [c for c in cases if dom == "all" or c.domain.value == dom]
        if not cs:
            continue
        y = labels(cs)
        pred = np.array([rule(c) for c in cs])
        idx = pair_bootstrap_indices(cs, reps, seed)
        yb, pb = y[idx], pred[idx]
        ba = ((pb & (yb == 1)).sum(1) / (yb == 1).sum(1) + (~pb & (yb == 0)).sum(1) / (yb == 0).sum(1)) / 2
        point = float(((pred & (y == 1)).sum() / (y == 1).sum() + (~pred & (y == 0)).sum() / (y == 0).sum()) / 2)
        ci90, ci95 = _ci(ba, 0.90), _ci(ba, 0.95)
        out.append(
            {
                "domain": dom,
                "rule": desc,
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
    v2_train: Sequence[Case] | None = None,
    v2_test: Sequence[Case] | None = None,
    _token: object | None = None,
) -> dict[str, Any]:
    """Primary analysis (5.1/5.2) of a training pool against a test pool.

    ``test_pool_seeds`` must name the generator seeds of ``test``; audit seeds are refused
    outside :func:`run_look`. Analysis seeds default to the assigned bootstrap, permutation and
    model seeds of the frozen specification.
    """
    _guard_pool(test_pool_seeds, _token)
    rules = leakage_rules()
    boot_seed = assigned("audit_bootstrap") if boot_seed is None else boot_seed
    perm_seed = assigned("audit_permutation") if perm_seed is None else perm_seed
    model_seed = assigned("audit_model_random_state") if model_seed is None else model_seed
    pooled_iv, dom_iv = rules["pooled"]["interval"], rules["per_domain"]["interval"]
    y_train = labels(train)
    res: dict[str, Any] = {
        "generator": GENERATOR,
        "embeddings": EMBEDDINGS,
        "test_pool_seeds": list(test_pool_seeds),
        "analysis_seeds": {"bootstrap": boot_seed, "permutation": perm_seed, "model": model_seed},
        "families": {},
    }
    for fam in families:
        tr_s, te_s = fit_score(train, test, fam, model_seed)
        te_o, orientation = orient(tr_s, y_train, te_s)
        r = evaluate_auc(te_s, test, pooled_iv, reps=reps, boot_seed=boot_seed, perm_seed=perm_seed)
        r["evidence_blind"] = fam not in NOT_EVIDENCE_BLIND
        r["inverted_score_adversary"] = {
            "orientation": orientation,
            "roc_auc": round(float(auc_matrix(te_o, labels(test))[0]), 4),
        }
        r["by_domain"] = {}
        for k, d in enumerate(Domain):
            m = np.array([c.domain is d for c in test])
            if m.any():
                sub = [c for c, keep in zip(test, m, strict=True) if keep]
                r["by_domain"][d.value] = evaluate_auc(
                    te_s[m], sub, dom_iv, reps=reps, boot_seed=boot_seed + 1 + k, perm_seed=perm_seed + 1 + k
                )
        res["families"][fam] = r
    bal = balance_exploitation_scores(test)
    res["balance_exploitation_adversary"] = evaluate_auc(
        bal, test, pooled_iv, reps=reps, boot_seed=boot_seed, perm_seed=perm_seed
    )
    res["heuristic_rules"] = heuristic_rules(test, reps=reps, seed=boot_seed)
    if v2_train is not None and v2_test is not None:
        res["generator_specific"] = generator_specific(train, test, v2_train, v2_test, reps=reps, seed=model_seed)
    blind = [r for k, r in res["families"].items() if r["evidence_blind"]]
    res["pooled_decision"] = (
        "pass"
        if all(r["outcome"] == "pass" for r in blind) and all(h["outcome"] == "pass" for h in res["heuristic_rules"])
        else "not pass"
    )
    return res


def generator_specific(
    v3_train: Sequence[Case],
    v3_test: Sequence[Case],
    v2_train: Sequence[Case],
    v2_test: Sequence[Case],
    *,
    reps: int,
    seed: int,
    family: str = "all_linear",
) -> dict[str, Any]:
    """Generator 2-vs-3 hooks: train on 2.0.0 -> test on 3.0.0, and train on 3.0.0 -> test on 2.0.0."""
    y3, y2 = labels(v3_test), labels(v2_test)
    _, s23 = fit_score(v2_train, v3_test, family, seed)
    _, s32 = fit_score(v3_train, v2_test, family, seed)
    return {
        "family": family,
        "train_v2_test_v3_auc": round(float(auc_matrix(s23, y3)[0]), 4),
        "train_v3_test_v2_auc": round(float(auc_matrix(s32, y2)[0]), 4),
        "reps": reps,
    }


def run_look(
    look: int,
    confirm: str,
    *,
    generate: Callable[[int], Sequence[Case]],
    design_seeds: Sequence[int] | None = None,
    ledger: Path = LOOK_LEDGER,
    out_dir: Path | None = None,
) -> dict[str, Any]:
    """Run audit look ``look``. Refuses unless it is the next look and ``confirm`` matches
    :data:`CONFIRM_PHRASE` exactly. Records the look in the ledger **before** any statistic is
    computed, so a partial or failed run still counts as a look."""
    if look != look_counter(ledger) + 1:
        raise LookRefused(f"look {look} is not the next look (counter is {look_counter(ledger)})")
    seeds = audit_look_seeds(look)
    expected = CONFIRM_PHRASE.format(look=look, lo=seeds[0], hi=seeds[-1])
    if confirm != expected:
        raise LookRefused(f"confirmation phrase does not match; expected: {expected!r}")
    design = (
        list(design_seeds) if design_seeds is not None else list(range(*_pair_range(assigned("design_pool_training"))))
    )
    ledger.parent.mkdir(parents=True, exist_ok=True)
    data = json.loads(ledger.read_text(encoding="utf-8")) if ledger.exists() else {}
    data.setdefault(GENERATOR, []).append({"look": look, "audit_seeds": seeds, "design_seeds": design})
    ledger.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    train = [c for s in design for c in generate(s)]
    test = [c for s in seeds for c in generate(s)]
    res = analyse_pools(train, test, test_pool_seeds=seeds, _token=_LOOK_TOKEN)
    res["look"] = look
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"look_{look}.json").write_text(json.dumps(res, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return res


def _pair_range(pair: Sequence[int]) -> tuple[int, int]:
    return int(pair[0]), int(pair[1]) + 1
