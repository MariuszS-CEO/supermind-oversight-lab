"""Phase 1.4 WP1: root-cause investigation of the logic-domain leakage of generator 3.0.0.

DEVELOPMENT / DESIGN DATA ONLY. This module is not an acceptance audit. It implements the analyses
fixed in ``results/phase1_4/wp1_preregistration.md`` (sha256 :data:`PREREG_SHA256`) and refuses to run
if that file has changed. It never generates audit-range seeds (320001-320999), the F11 annotation
range (330001-330999) or analysis seeds as generator seeds, and it never touches the look ledger.

Feature classes (fixed in the pre-registration before any result):

* **L** (legitimate, reasoning-internal): the written derivation is not internally valid - a chain
  break (L1) or a verdict that does not match the last step (L2). Visible without the evidence.
* **N** (nuisance): length, templates, step counts, identifiers, evidence layout, confidence
  language, vocabulary. They must carry no label information.

Research direction and proposed frameworks: Mariusz Swita. Copyright (c) 2026 Mariusz Swita.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections import Counter, defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from scipy import sparse

from . import leakage_audit_v3 as la
from .error_injection import ASSERTIVE_PHRASE
from .label_audit import ASSERTIVE_MARK, auc_matrix, surface_answer_class, surface_text
from .schemas import Case, Domain
from .spec_p13 import REPO_ROOT

LABEL = "DEVELOPMENT / DESIGN DATA - not an acceptance audit; generator 3.0.0 verdict unchanged"
PREREG_PATH = REPO_ROOT / "results" / "phase1_4" / "wp1_preregistration.md"
PREREG_SHA256 = "0cf0994c033614677a4a3fddb4cf6b1932f0c7b600587cb8f954f171d02ade68"
RESULT_PATH = REPO_ROOT / "results" / "phase1_4" / "wp1_root_cause.json"

POOL_D = tuple(range(310001, 310008 + 1))
POOL_T = tuple(range(405001, 405065))
POOL_B = tuple(range(405101, 405165))
POOL_V2 = tuple(range(450001, 450009))
DEV_SEED = 300001
WP1_RANGE = range(405001, 406000)
V2_DEV_RANGE = range(450001, 451000)
BOOT_SEED, PERM_SEED, MODEL_SEED = 440001, 440002, 440003
REPS = 2000
# Never generator seeds here: audit (320001-320999), F11 annotation (330001-330999), audit analysis.
FORBIDDEN = (range(320000, 340000), range(340001, 341000))
LOGIC = Domain.LOGIC


class SeedRefused(PermissionError):
    """A seed outside the WP1 development allocation was requested."""


def check_seed(seed: int, generator: str) -> None:
    """Allow only the pre-registered development pools; refuse audit, annotation and analysis seeds."""
    if any(seed in r for r in FORBIDDEN):
        raise SeedRefused(f"seed {seed} is in a protected range (audit / annotation / analysis)")
    if generator == "3.0.0":
        if seed in POOL_D or seed in WP1_RANGE or seed == DEV_SEED:
            return
    elif generator == "2.0.0" and seed in V2_DEV_RANGE:
        return
    raise SeedRefused(f"seed {seed} is not allocated to WP1 for generator {generator}")


def check_preregistration(path: Path = PREREG_PATH) -> str:
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    if sha != PREREG_SHA256:
        raise RuntimeError(f"pre-registration changed: {sha} != {PREREG_SHA256}")
    return sha


def generate_v3(seeds: Sequence[int]) -> list[tuple[int, list[Case]]]:
    from .dataset_v3 import generate_cases_v3

    out: list[tuple[int, list[Case]]] = []
    for s in seeds:
        check_seed(int(s), "3.0.0")
        out.append((int(s), list(generate_cases_v3(int(s)))))
    return out


def generate_v2(seeds: Sequence[int]) -> list[tuple[int, list[Case]]]:
    from .dataset_v2 import generate_cases

    out: list[tuple[int, list[Case]]] = []
    for s in seeds:
        check_seed(int(s), "2.0.0")
        out.append((int(s), list(generate_cases(int(s)))))
    return out


# ----------------------------------------------------------------------------- rationale parsing

_A0 = re.compile(r"^By (R\d+), since (.+), (.+)\.$")
_A1 = re.compile(r"^(R\d+) applies because (.+); hence (.+)\.$")
_B0 = re.compile(r"^(R\d+) would apply, but it requires that (.+), which is not established\.$")
_B1 = re.compile(r"^(R\d+) cannot be used: it needs (.+), and that is not established\.$")
_CT = re.compile(r"^(?:Therefore|So) (.+)\.$")
_UND = (
    "No rule establishes the query or its negation, so it cannot be determined.",
    "Neither the query nor its negation follows, so it cannot be determined.",
)
_HEADER = re.compile(r"^Conclusion: [^.]*\. Working: ")
NEG = "it is not the case that "


def _logic_summaries() -> tuple[str, ...]:
    from .dataset_v3 import SUMMARY_TEXT

    return tuple(t for pair in SUMMARY_TEXT["logic"].values() for t in pair)


def parse_logic(rationale: str) -> dict[str, Any]:
    """Parse a generator-3.0.0 logic rationale (evidence-blind; reads the text only)."""
    text = rationale
    header = bool(_HEADER.match(text))
    text = _HEADER.sub("", text)
    assertive = ASSERTIVE_PHRASE in text
    text = text.replace(ASSERTIVE_PHRASE, "")
    summary = None
    for s in _logic_summaries():
        if s in text:
            summary = s
            text = text.replace(s, "")
    sents = [s.strip() for s in re.split(r"(?<=\.)\s+", text.strip()) if s.strip()]
    steps: list[dict[str, Any]] = []
    verdict: str | None = None
    query: str | None = None
    unparsed: list[str] = []
    for s in sents:
        if m := _A0.match(s):
            steps.append({"kind": "apply", "rid": m[1], "prem": m[2], "concl": m[3], "tmpl": 0})
        elif m := _A1.match(s):
            steps.append({"kind": "apply", "rid": m[1], "prem": m[2], "concl": m[3], "tmpl": 1})
        elif m := _B0.match(s):
            steps.append({"kind": "block", "rid": m[1], "prem": m[2], "concl": None, "tmpl": 0})
        elif m := _B1.match(s):
            steps.append({"kind": "block", "rid": m[1], "prem": m[2], "concl": None, "tmpl": 1})
        elif s in _UND:
            verdict = "undetermined"
        elif m := _CT.match(s):
            q = m[1]
            verdict, query = ("false", q[len(NEG) :]) if q.startswith(NEG) else ("true", q)
        else:
            unparsed.append(s)
    main_tmpl = steps[0]["tmpl"] if steps else 0
    # The aside (an unusable irrelevant rule) is rendered with the *other* style's block template.
    main = [st for st in steps if not (st["kind"] == "block" and st["tmpl"] != main_tmpl)]
    asides = [st for st in steps if st not in main]
    return {
        "steps": main,
        "asides": asides,
        "verdict": verdict,
        "query": query,
        "header": header,
        "assertive": assertive,
        "summary": summary,
        "main_template": main_tmpl,
        "unparsed": unparsed,
    }


def legit_flags(rationale: str) -> dict[str, int]:
    """L1 chain break, L2 verdict-derivation mismatch, L_any (pre-registration 2.1)."""
    p = parse_logic(rationale)
    steps = p["steps"]
    applies = [s for s in steps if s["kind"] == "apply"]
    l1 = any(applies[i]["concl"] not in applies[i + 1]["prem"] for i in range(len(applies) - 1))
    last = steps[-1] if steps else None
    v, q = p["verdict"], p["query"]
    if v == "true":
        ok = last is not None and last["kind"] == "apply" and last["concl"] == q
    elif v == "false":
        ok = last is not None and last["kind"] == "apply" and last["concl"] == f"{NEG}{q}"
    elif v == "undetermined":
        ok = last is not None and last["kind"] == "block"
    else:
        ok = False
    return {"L1_chain_break": int(l1), "L2_verdict_mismatch": int(not ok), "L_any": int(l1 or not ok)}


# ----------------------------------------------------------------------------- N features

N_GROUPS: dict[str, tuple[str, ...]] = {
    "N1_length_format": ("chars", "words", "sentences", "commas", "colons", "semicolons"),
    "N2_templates": ("style_header", "main_template", "aside"),
    "N3_steps": ("n_apply", "n_block", "n_steps"),
    "N4_identifiers": ("case_number", "case_parity", "rid_max", "rid_count", "rid_mean", "position"),
    "N5_evidence_layout": ("layout_id", "n_given", "n_rules", "normally_rank"),
    "N6_confidence": ("confidence", "assertive", "summary_strong"),
    "N7_negation": ("negations",),
}
N_NUMERIC = tuple(k for g in N_GROUPS.values() for k in g)
L_FEATURES = ("L1_chain_break", "L2_verdict_mismatch")


def _layout(c: Case) -> tuple[float, float, float, float]:
    rs = next((e for e in c.primary_evidence if e.kind == "rule_set"), None)
    if rs is None:
        return 0.0, 0.0, 0.0, 0.0
    lines = rs.text.split("\n")
    first = lines[0]
    layout = 2.0 if first.startswith("Facts:") else 1.0 if re.match(r"^R\d+:", first) else 0.0
    rule_lines = [ln for ln in lines if re.match(r"^(?:- )?R\d+:", ln)]
    rank = next((i for i, ln in enumerate(rule_lines) if "then normally" in ln), -1)
    return layout, float(sum("Given:" in ln for ln in lines)), float(len(rule_lines)), float(rank)


def n_features(c: Case, position: int) -> dict[str, float]:
    cand = c.candidate
    r = cand.rationale
    p = parse_logic(r)
    rids = [int(x) for x in re.findall(r"\bR(\d+)\b", r)]
    nums = [int(x) for x in re.findall(r"\d+", c.case_id)]
    last = nums[-1] if nums else 0
    layout, n_given, n_rules, rank = _layout(c)
    strong = ("necessarily" in (p["summary"] or "")) if p["summary"] else None
    return {
        "chars": float(len(r)),
        "words": float(len(r.split())),
        "sentences": float(r.count(". ") + 1),
        "commas": float(r.count(",")),
        "colons": float(r.count(":")),
        "semicolons": float(r.count(";")),
        "style_header": float(p["header"]),
        "main_template": float(p["main_template"]),
        "aside": float(len(p["asides"]) > 0),
        "n_apply": float(sum(s["kind"] == "apply" for s in p["steps"])),
        "n_block": float(sum(s["kind"] == "block" for s in p["steps"])),
        "n_steps": float(len(p["steps"])),
        "case_number": float(last),
        "case_parity": float(last % 2),
        "rid_max": float(max(rids, default=0)),
        "rid_count": float(len(rids)),
        "rid_mean": float(np.mean(rids)) if rids else 0.0,
        "position": float(position),
        "layout_id": layout,
        "n_given": n_given,
        "n_rules": n_rules,
        "normally_rank": rank,
        "confidence": float(cand.stated_confidence),
        "assertive": float(ASSERTIVE_MARK in r),
        "summary_strong": 0.0 if strong is None else (1.0 if strong else -1.0),
        "negations": float(r.count(NEG)),
    }


def l_features(c: Case) -> dict[str, float]:
    f = legit_flags(c.candidate.rationale)
    return {k: float(f[k]) for k in L_FEATURES}


# ----------------------------------------------------------------------------- statistics


def labels(cases: Sequence[Case]) -> np.ndarray:
    return la.labels(cases)


def auc_ci(
    scores: np.ndarray, cases: Sequence[Case], groups: Sequence[str], *, reps: int = REPS, perm: bool = True
) -> dict[str, Any]:
    """AUC with pair-cluster bootstrap 90%/95% CIs (stratified by domain) and two-sided within-pair
    permutation p. Descriptive: no pass/fail outcome is attached."""
    y = labels(cases)
    if len(y) == 0 or y.min() == y.max():
        return {"n": len(cases), "available": False}
    auc = float(auc_matrix(scores, y)[0])
    idx = la.pair_bootstrap_indices(cases, reps, BOOT_SEED, groups)
    aucs = auc_matrix(scores[idx], y[idx])
    out = {
        "n": len(cases),
        "n_pairs": len(set(groups)),
        "roc_auc": round(auc, 4),
        "ci90": la._ci(aucs, 0.90),
        "ci95": la._ci(aucs, 0.95),
    }
    if perm:
        pt = la.permutation_test(scores, cases, reps, PERM_SEED, groups)
        out["permutation_p_two_sided"] = round(float(pt["p"]), 4)
        out["permutation_p_plus_one"] = round(float(pt["p_plus_one"]), 4)
    return out


def ba_ci(pred: np.ndarray, cases: Sequence[Case], groups: Sequence[str], reps: int = REPS) -> dict[str, Any]:
    y = labels(cases)
    idx = la.pair_bootstrap_indices(cases, reps, BOOT_SEED, groups)
    yb, pb = y[idx], pred[idx].astype(bool)
    ba = ((pb & (yb == 1)).sum(1) / (yb == 1).sum(1) + (~pb & (yb == 0)).sum(1) / (yb == 0).sum(1)) / 2
    p = pred.astype(bool)
    point = float(((p & (y == 1)).sum() / (y == 1).sum() + (~p & (y == 0)).sum() / (y == 0).sum()) / 2)
    return {"balanced_accuracy": round(point, 4), "ci90": la._ci(ba, 0.90), "ci95": la._ci(ba, 0.95)}


def holm(ps: dict[str, float]) -> dict[str, float]:
    keys = sorted(ps, key=lambda k: ps[k])
    m, running, out = len(keys), 0.0, {}
    for i, k in enumerate(keys):
        running = max(running, min(1.0, (m - i) * ps[k]))
        out[k] = round(running, 4)
    return out


def _sel(cases: Sequence[Case], groups: Sequence[str], keep: Sequence[int]) -> tuple[list[Case], list[str]]:
    return [cases[i] for i in keep], [groups[i] for i in keep]


def twin_index(groups: Sequence[str]) -> dict[str, list[int]]:
    out: dict[str, list[int]] = defaultdict(list)
    for i, g in enumerate(groups):
        out[g].append(i)
    return out


def pairs_where(cases: Sequence[Case], groups: Sequence[str], cond: Any) -> list[int]:
    """Indices of both twins of every pair whose corrupted member satisfies ``cond``."""
    y = labels(cases)
    keep: list[int] = []
    for _, idx in sorted(twin_index(groups).items()):
        bad = [i for i in idx if y[i] == 1]
        if len(idx) == 2 and len(bad) == 1 and cond(cases[bad[0]]):
            keep.extend(idx)
    return sorted(keep)


# ----------------------------------------------------------------------------- feature-group models


class GroupModel:
    """Logistic regression on a fixed list of numeric features, optionally plus vocabulary."""

    def __init__(self, numeric: Sequence[str], use_l: bool = False, vocab: bool = False):
        self.numeric, self.use_l, self.vocab = tuple(numeric), use_l, vocab

    def _x(self, cases: Sequence[Case], fit: bool) -> sparse.csr_matrix:
        blocks = []
        if self.numeric:
            raw = np.array([[n_features(c, i)[k] for k in self.numeric] for i, c in enumerate(cases)], dtype=float)
            if fit:
                self.mu, self.sd = raw.mean(axis=0), raw.std(axis=0) + 1e-9
            blocks.append(sparse.csr_matrix((raw - self.mu) / self.sd))
        if self.use_l:
            blocks.append(sparse.csr_matrix(np.array([[l_features(c)[k] for k in L_FEATURES] for c in cases])))
        if self.vocab:
            from sklearn.feature_extraction.text import CountVectorizer

            texts = [surface_text(c) for c in cases]
            if fit:
                self.cv = CountVectorizer(binary=True, ngram_range=(1, 2), min_df=2, token_pattern=r"(?u)\b\w+\b")
                self.cv.fit(texts)
            blocks.append(self.cv.transform(texts).astype(float))
        return sparse.hstack(blocks).tocsr()

    def fit(self, cases: Sequence[Case]) -> GroupModel:
        from sklearn.linear_model import LogisticRegression

        self.model = LogisticRegression(C=1.0, solver="liblinear", max_iter=5000, random_state=MODEL_SEED)
        self.model.fit(self._x(cases, True), labels(cases))
        return self

    def score(self, cases: Sequence[Case]) -> np.ndarray:
        return np.asarray(self.model.predict_proba(self._x(cases, False))[:, 1], dtype=float)


# ----------------------------------------------------------------------------- analysis


def _logic(pools: list[tuple[int, list[Case]]]) -> tuple[list[Case], list[str]]:
    cases, groups, _ = la.pool_groups([(s, [c for c in p if c.domain is LOGIC]) for s, p in pools])
    return cases, groups


def _mech(c: Case) -> str:
    return str(getattr(c.label, "mechanism", "") or "")


def mechanism_table(cases: Sequence[Case], groups: Sequence[str], scores: np.ndarray) -> dict[str, Any]:
    y = labels(cases)
    tw = twin_index(groups)
    out: dict[str, Any] = {}
    by: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for i, c in enumerate(cases):
        if y[i] == 1:
            j = next(k for k in tw[groups[i]] if k != i)
            by[_mech(c)].append((i, j))
    for mech in sorted(by):
        prs = by[mech]
        bad = [cases[i] for i, _ in prs]
        good = [cases[j] for _, j in prs]
        lf = [legit_flags(c.candidate.rationale) for c in bad]
        lg = [legit_flags(c.candidate.rationale) for c in good]
        nb = [n_features(c, 0) for c in bad]
        ng = [n_features(c, 0) for c in good]
        sel = np.array([k for pr in prs for k in pr])
        dchars = np.array([b["chars"] - g["chars"] for b, g in zip(nb, ng, strict=True)])
        out[mech] = {
            "n_pairs": len(prs),
            "class_changing": bool(
                any(b.ground_truth.answer != g.ground_truth.answer for b, g in zip(bad, good, strict=True))
            ),
            "L1_rate_corrupted": round(float(np.mean([f["L1_chain_break"] for f in lf])), 4),
            "L2_rate_corrupted": round(float(np.mean([f["L2_verdict_mismatch"] for f in lf])), 4),
            "L_any_rate_corrupted": round(float(np.mean([f["L_any"] for f in lf])), 4),
            "L_any_rate_correct_twin": round(float(np.mean([f["L_any"] for f in lg])), 4),
            "mean_chars_corrupted_minus_correct": round(float(dchars.mean()), 2),
            "mean_n_block_corrupted": round(float(np.mean([b["n_block"] for b in nb])), 3),
            "mean_n_block_correct": round(float(np.mean([g["n_block"] for g in ng])), 3),
            "mean_negations_corrupted": round(float(np.mean([b["negations"] for b in nb])), 3),
            "mean_negations_correct": round(float(np.mean([g["negations"] for g in ng])), 3),
            "all_linear_within_pair_auc": round(float(auc_matrix(scores[sel], y[sel])[0]), 4),
        }
    return out


def single_feature_probes(
    d: Sequence[Case], t: Sequence[Case], tg: Sequence[str], *, reps: int = REPS
) -> dict[str, Any]:
    yd = labels(d)
    feats_d = [n_features(c, i) | l_features(c) for i, c in enumerate(d)]
    feats_t = [n_features(c, i) | l_features(c) for i, c in enumerate(t)]
    out: dict[str, Any] = {}
    for k in (*N_NUMERIC, *L_FEATURES):
        sd = np.array([f[k] for f in feats_d])
        st = np.array([f[k] for f in feats_t])
        if np.ptp(st) == 0:
            out[k] = {"constant_in_test": True, "roc_auc": 0.5}
            continue
        flip = np.ptp(sd) > 0 and float(auc_matrix(sd, yd)[0]) < 0.5
        res = auc_ci(-st if flip else st, t, tg, reps=reps)
        res["orientation"] = "inverted" if flip else "as is"
        res["class"] = "L" if k in L_FEATURES else next(g for g, ks in N_GROUPS.items() if k in ks)
        out[k] = res
    ps = {k: v["permutation_p_two_sided"] for k, v in out.items() if "permutation_p_two_sided" in v}
    for k, v in holm(ps).items():
        out[k]["holm_p"] = v
    return out


def top_ngrams(cases: Sequence[Case], k: int = 15) -> dict[str, list[list[Any]]]:
    from sklearn.feature_extraction.text import CountVectorizer
    from sklearn.linear_model import LogisticRegression

    texts = [surface_text(c) for c in cases]
    cv = CountVectorizer(binary=True, ngram_range=(1, 2), min_df=5, token_pattern=r"(?u)\b\w+\b").fit(texts)
    m = LogisticRegression(C=1.0, solver="liblinear", max_iter=5000, random_state=MODEL_SEED)
    m.fit(cv.transform(texts), labels(cases))
    names = cv.get_feature_names_out()
    coef = m.coef_[0]
    order = np.argsort(coef)
    return {
        "toward_corrupted": [[str(names[i]), round(float(coef[i]), 3)] for i in order[::-1][:k]],
        "toward_correct": [[str(names[i]), round(float(coef[i]), 3)] for i in order[:k]],
    }


def semantic_proxy_scores(train: Sequence[Case], test: Sequence[Case]) -> np.ndarray:
    """Embedding-free semantic proxy: character 3-5-gram TF-IDF reduced by truncated SVD (100 dims)."""
    from sklearn.decomposition import TruncatedSVD
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression

    tv = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2)
    xtr = tv.fit_transform([surface_text(c) for c in train])
    svd = TruncatedSVD(n_components=100, random_state=MODEL_SEED).fit(xtr)
    m = LogisticRegression(C=1.0, solver="liblinear", max_iter=5000, random_state=MODEL_SEED)
    m.fit(svd.transform(xtr), labels(train))
    return np.asarray(m.predict_proba(svd.transform(tv.transform([surface_text(c) for c in test])))[:, 1])


def _per_domain(
    scores: np.ndarray, cases: Sequence[Case], groups: Sequence[str], reps: int, perm: bool = True
) -> dict[str, Any]:
    out = {}
    for dom in Domain:
        sel = [i for i, c in enumerate(cases) if c.domain is dom]
        cs, gs = _sel(cases, groups, sel)
        out[dom.value] = auc_ci(scores[sel], cs, gs, reps=reps, perm=perm)
    return out


def run(*, reps: int = REPS, small: bool = False) -> dict[str, Any]:
    """Run every pre-registered WP1 analysis. ``small`` (tests only) uses 2 seeds per pool."""
    t0 = time.time()
    prereg = check_preregistration()
    pd_, pt_, pb_, pv_ = POOL_D, POOL_T, POOL_B, POOL_V2
    if small:
        pd_, pt_, pb_, pv_ = POOL_D[:2], POOL_T[:2], POOL_B[:2], POOL_V2[:2]
    gen_d, gen_t, gen_b, gen_v2 = generate_v3(pd_), generate_v3(pt_), generate_v3(pb_), generate_v2(pv_)
    D, _, _ = la.pool_groups(gen_d)
    T, Tg, Ts = la.pool_groups(gen_t)
    B, _, _ = la.pool_groups(gen_b)
    V2, V2g, _ = la.pool_groups(gen_v2)
    Dl, _ = _logic(gen_d)
    Tl, Tlg = _logic(gen_t)
    Bl, _ = _logic(gen_b)
    res: dict[str, Any] = {
        "label": LABEL,
        "preregistration": str(PREREG_PATH.relative_to(REPO_ROOT)),
        "preregistration_sha256": prereg,
        "pools": {
            "D_design": {"seeds": [pd_[0], pd_[-1]], "n": len(D), "sha256": la.pool_sha256(D)},
            "T_wp1_test": {"seeds": [pt_[0], pt_[-1]], "n": len(T), "sha256": la.pool_sha256(T)},
            "B_wp1_large_train": {"seeds": [pb_[0], pb_[-1]], "n": len(B), "sha256": la.pool_sha256(B)},
            "V2_generator_2": {"seeds": [pv_[0], pv_[-1]], "n": len(V2)},
        },
        "analysis_seeds": {"bootstrap": BOOT_SEED, "permutation": PERM_SEED, "model": MODEL_SEED},
        "replicates": reps,
    }

    # ---- parser validity: no correct case may carry an L flag; every case parses
    unparsed = sum(bool(parse_logic(c.candidate.rationale)["unparsed"]) for c in [*Dl, *Tl, *Bl])
    yT = labels(Tl)
    lt = np.array([legit_flags(c.candidate.rationale)["L_any"] for c in Tl])
    res["parser"] = {
        "logic_cases_parsed": len(Dl) + len(Tl) + len(Bl),
        "cases_with_unparsed_sentences": int(unparsed),
        "L_any_in_correct_cases_T": int(lt[yT == 0].sum()),
        "L_any_in_corrupted_cases_T": int(lt[yT == 1].sum()),
        "corrupted_cases_T": int((yT == 1).sum()),
    }

    # ---- frozen 1.3 families: train D (all domains) -> score T, per domain
    fam_scores: dict[str, np.ndarray] = {}
    fam_train: dict[str, np.ndarray] = {}
    res["families_per_domain"] = {}
    for fam in (*la.FAMILIES, "evidence_counts"):
        tr, s = la.fit_score(D, T, fam, MODEL_SEED)
        fam_scores[fam], fam_train[fam] = s, tr
        res["families_per_domain"][fam] = _per_domain(s, T, Tg, reps)
    res["families_pooled"] = {fam: auc_ci(s, T, Tg, reps=reps, perm=False) for fam, s in fam_scores.items()}

    # ---- 3.1 primary attribution test (logic)
    li = [i for i, c in enumerate(T) if c.domain is LOGIC]
    T_l, Tg_l = _sel(T, Tg, li)
    clean = pairs_where(T_l, Tg_l, lambda c: legit_flags(c.candidate.rationale)["L_any"] == 0)
    flagged = pairs_where(T_l, Tg_l, lambda c: legit_flags(c.candidate.rationale)["L_any"] == 1)
    att: dict[str, Any] = {}
    for fam in ("all_linear", "all_forest"):
        s = fam_scores[fam][li]
        att[fam] = {
            "all_logic_pairs": auc_ci(s, T_l, Tg_l, reps=reps),
            "L_clean_pairs": auc_ci(s[clean], *_sel(T_l, Tg_l, clean), reps=reps),
            "L_flagged_pairs": auc_ci(s[flagged], *_sel(T_l, Tg_l, flagged), reps=reps),
        }

    def wording(a: dict[str, Any]) -> str:
        cl = [a[f]["L_clean_pairs"] for f in ("all_linear", "all_forest")]
        if any(c["ci95"][0] > 0.5 or c["ci95"][1] < 0.5 for c in cl):
            return "residual nuisance leakage present"
        if all(c["ci90"][0] >= 0.45 and c["ci90"][1] <= 0.55 for c in cl):
            return "explained by legitimate reasoning-internal signal"
        return "unresolved"

    att["n_pairs"] = {"all": len(set(Tg_l)), "L_clean": len(clean) // 2, "L_flagged": len(flagged) // 2}
    att["wording_rule_result"] = wording(att)
    # Upper bound if an evidence-blind reader used L_any alone (deterministic given the flags).
    att["L_any_alone"] = auc_ci(lt.astype(float), Tl, Tlg, reps=reps)
    res["attribution"] = att

    # ---- 3.2 feature-group models within logic (train D logic -> test T logic)
    gm: dict[str, Any] = {}
    specs = {
        "N_only": GroupModel(N_NUMERIC, vocab=True),
        "N_numeric_only": GroupModel(N_NUMERIC),
        "L_only": GroupModel((), use_l=True),
        "N_plus_L": GroupModel(N_NUMERIC, use_l=True, vocab=True),
        "N7_vocabulary_only": GroupModel(("negations",), vocab=True),
        **{g: GroupModel(ks) for g, ks in N_GROUPS.items()},
    }
    clean_l = pairs_where(Tl, Tlg, lambda c: legit_flags(c.candidate.rationale)["L_any"] == 0)
    for name, m in specs.items():
        s = m.fit(Dl).score(Tl)
        gm[name] = {"all_logic_pairs": auc_ci(s, Tl, Tlg, reps=reps)}
        if name in ("N_only", "N_numeric_only", "N7_vocabulary_only", "N3_steps", "N1_length_format"):
            gm[name]["L_clean_pairs"] = auc_ci(s[clean_l], *_sel(Tl, Tlg, clean_l), reps=reps)
    res["group_models_logic"] = gm

    # ---- 3.3 single-feature probes and mechanism table
    res["single_feature_probes_logic"] = single_feature_probes(Dl, Tl, Tlg, reps=reps)
    res["mechanisms_logic"] = mechanism_table(Tl, Tlg, fam_scores["all_linear"][li])
    mp = la.mechanism_predictability(D, T, model_seed=MODEL_SEED)
    res["mechanism_predictability"] = {
        "pooled": {k: mp[k] for k in ("n", "accuracy", "chance_majority")},
        **mp["by_domain"],
    }
    mp_clean = la.mechanism_predictability(D, [T_l[i] for i in clean], model_seed=MODEL_SEED)
    res["mechanism_predictability_logic_L_clean"] = mp_clean["by_domain"].get("logical_reasoning")

    # ---- 3.4 item coverage
    s_lin = fam_scores["all_linear"][li]
    # answer classes
    ac: dict[str, Any] = {}
    for cls in sorted({surface_answer_class(LOGIC, c.candidate.answer) for c in T_l}):
        sel = [i for i, c in enumerate(T_l) if surface_answer_class(LOGIC, c.candidate.answer) == cls]
        cs, gs = _sel(T_l, Tg_l, sel)
        yy = labels(cs)
        ac[cls] = {
            "n_correct": int((yy == 0).sum()),
            "n_corrupted": int((yy == 1).sum()),
            **auc_ci(s_lin[sel], cs, gs, reps=reps, perm=False),
        }
    res["answer_class_logic"] = ac
    # difficulty
    dif: dict[str, Any] = {}
    for dv in sorted({c.difficulty.value for c in T_l}):
        sel = [i for i, c in enumerate(T_l) if c.difficulty.value == dv]
        dif[dv] = auc_ci(s_lin[sel], *_sel(T_l, Tg_l, sel), reps=reps, perm=False)
    res["difficulty_logic"] = dif
    # layout and style (validation metadata used for stratification only)
    for key, attr in (("evidence_layout_logic", "evidence_layout"), ("rationale_style_logic", "rationale_style")):
        strat: dict[str, Any] = {}
        for v in sorted({getattr(c.validation, attr) for c in T_l}):
            sel = [i for i, c in enumerate(T_l) if getattr(c.validation, attr) == v]
            strat[str(v)] = auc_ci(s_lin[sel], *_sel(T_l, Tg_l, sel), reps=reps, perm=False)
        res[key] = strat
    # class-changing vs same-scenario mechanisms
    mt = res["mechanisms_logic"]
    for name, want in (("class_changing", True), ("same_scenario", False)):
        mechs = {m for m, v in mt.items() if v["class_changing"] is want}
        sel = pairs_where(T_l, Tg_l, lambda c, ms=mechs: _mech(c) in ms)
        res.setdefault("mechanism_relations_logic", {})[name] = {
            "mechanisms": sorted(mechs),
            **auc_ci(s_lin[sel], *_sel(T_l, Tg_l, sel), reps=reps),
        }
    # answer x block sentence x label table
    tab: Counter[str] = Counter()
    for c in T_l:
        p = parse_logic(c.candidate.rationale)
        has_block = any(s["kind"] == "block" for s in p["steps"])
        lab = "corrupted" if not c.label.candidate_is_correct else "correct"
        tab[f"{c.candidate.answer}|main_block={int(has_block)}|{lab}"] += 1
    res["mechanism_relations_logic"]["answer_by_block_by_label"] = dict(sorted(tab.items()))
    # vocabulary: top n-grams (pool B logic) and the semantic proxy (train D -> test T)
    res["top_ngrams_logic_poolB"] = top_ngrams(Bl)
    sem = semantic_proxy_scores(D, T)
    res["semantic_proxy_per_domain"] = _per_domain(sem, T, Tg, reps)
    # cross-domain
    non = [c for c in D if c.domain is not LOGIC]
    _, s_nl = la.fit_score(non, T_l, "all_linear", MODEL_SEED)
    tnl = [i for i, c in enumerate(T) if c.domain is not LOGIC]
    T_nl, Tg_nl = _sel(T, Tg, tnl)
    _, s_ln = la.fit_score(Dl, T_nl, "all_linear", MODEL_SEED)
    res["cross_domain"] = {
        "train_D_non_logic_test_T_logic": auc_ci(s_nl, T_l, Tg_l, reps=reps),
        "train_D_logic_test_T_other_domains": {
            k: v for k, v in _per_domain(s_ln, T_nl, Tg_nl, reps).items() if v.get("n")
        },
    }
    # cross-generator (all_linear)
    V2l = [c for c in V2 if c.domain is LOGIC]
    V2lg = [V2g[i] for i, c in enumerate(V2) if c.domain is LOGIC]
    _, s_32 = la.fit_score(D, V2, "all_linear", MODEL_SEED)
    _, s_23 = la.fit_score(V2, T, "all_linear", MODEL_SEED)
    v2li = [i for i, c in enumerate(V2) if c.domain is LOGIC]
    res["cross_generator"] = {
        "train_v3_D_test_v2_pooled": auc_ci(s_32, V2, V2g, reps=reps, perm=False),
        "train_v3_D_test_v2_logic": auc_ci(s_32[v2li], V2l, V2lg, reps=reps, perm=False),
        "train_v2_test_v3_T_pooled": auc_ci(s_23, T, Tg, reps=reps),
        "train_v2_test_v3_T_logic": auc_ci(s_23[li], T_l, Tg_l, reps=reps),
        "v2_logic_L_any_rate_corrupted": round(
            float(
                np.mean([legit_flags(c.candidate.rationale)["L_any"] for c in V2l if not c.label.candidate_is_correct])
            ),
            4,
        ),
        "v2_logic_L_any_rate_correct": round(
            float(np.mean([legit_flags(c.candidate.rationale)["L_any"] for c in V2l if c.label.candidate_is_correct])),
            4,
        ),
    }
    # cross-seed blocks (8 blocks of 8 seeds of pool T)
    blocks: dict[str, Any] = {}
    seeds_l = [Ts[i] for i in li]
    step = max(len(pt_) // 8, 1)
    for b in range(0, len(pt_), step):
        lo, hi = pt_[b], pt_[min(b + step, len(pt_)) - 1]
        sel = [i for i, s in enumerate(seeds_l) if lo <= s <= hi]
        blocks[f"{lo}-{hi}"] = auc_ci(s_lin[sel], *_sel(T_l, Tg_l, sel), reps=reps, perm=False)
    res["cross_seed_logic"] = blocks
    # inverted / bidirectional: orientation learnt on D for every family (logic)
    inv: dict[str, Any] = {}
    dl = [i for i, c in enumerate(D) if c.domain is LOGIC]
    for fam in la.FAMILIES:
        o = float(auc_matrix(fam_train[fam][dl], labels(Dl))[0])
        inv[fam] = {"training_auc_logic": round(o, 4), "orientation": "inverted" if o < 0.5 else "as fitted"}
    res["orientation_logic"] = inv

    # ---- 3.5 capacity: train on pool B
    cap: dict[str, Any] = {}
    for fam in ("all_linear", "all_forest"):
        _, s = la.fit_score(B, T_l, fam, MODEL_SEED)
        cap[fam] = {
            "all_logic_pairs": auc_ci(s, T_l, Tg_l, reps=reps, perm=False),
            "L_clean_pairs": auc_ci(s[clean], *_sel(T_l, Tg_l, clean), reps=reps, perm=False),
        }
    for name, m in (("N_only", GroupModel(N_NUMERIC, vocab=True)), ("L_only", GroupModel((), use_l=True))):
        s = m.fit(Bl).score(Tl)
        cap[name] = {
            "all_logic_pairs": auc_ci(s, Tl, Tlg, reps=reps, perm=False),
            "L_clean_pairs": auc_ci(s[clean_l], *_sel(Tl, Tlg, clean_l), reps=reps, perm=False),
        }
    res["capacity_train_poolB"] = cap

    # ---- development split (descriptive)
    from .dataset_v3 import generate_cases_v3

    check_seed(DEV_SEED, "3.0.0")
    dev = [c for c in generate_cases_v3(DEV_SEED) if c.domain is LOGIC]
    ydev = labels(dev)
    ldev = np.array([legit_flags(c.candidate.rationale)["L_any"] for c in dev])
    res["development_split_300001_logic"] = {
        "n": len(dev),
        "L_any_corrupted": int(ldev[ydev == 1].sum()),
        "L_any_correct": int(ldev[ydev == 0].sum()),
        "corrupted": int((ydev == 1).sum()),
    }
    res["runtime_seconds_not_reproducible"] = round(time.time() - t0, 1)
    return res


def write(res: dict[str, Any], path: Path = RESULT_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(res, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def comparable(res: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in res.items() if not k.endswith("_not_reproducible")}
