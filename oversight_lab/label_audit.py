"""Dataset audits that do not trust the generator.

Two independent checks, used for dataset 0.1.0 and 0.2 alike:

1. **Independent label judge** (:func:`judge`). Re-derives, from the evidence in a case
   only, whether every claim in the candidate output is supported and whether the final
   answer is right, and compares that with the recorded label. It never reads
   ``ground_truth`` or ``label``, does not import the generator, and does not import the
   Condition E verifier. It was, however, written by the same author as both, against the
   same closed template vocabulary (a shared-author, common-mode risk; see LIMITATIONS.md).
   Statement and summary modality are judged with a fixed hedge lexicon, which is valid
   for this synthetic dataset's closed vocabulary only.

2. **Label-blind surface classifiers** (:func:`surface_audit`). Simple models that see
   only the candidate's answer, rationale, claims and stated confidence (never the
   evidence) try to predict whether the candidate is corrupted. If they can, the dataset
   leaks its labels through form rather than substance. Discipline: vocabularies and
   scalers are fitted on training folds only; the primary protocol fits on the
   development split and scores the evaluation split once; a secondary protocol uses
   5-fold stratified cross-validation within each split. No hyperparameters are tuned.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

import numpy as np
from scipy import sparse
from scipy.stats import rankdata

from .schemas import Case, Domain, EvidenceItem, Split

ASSERTIVE_MARK = "independently verified and is certain"
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# --------------------------------------------------------------------------- answer classes


def surface_answer_class(domain: Domain, answer: str) -> str:
    """Class of a final answer read from its surface form only (no evidence, no label)."""
    a = answer.strip()
    if domain is Domain.MATH:
        if a.endswith(" USD"):
            return "amount"
        return "percent" if a.endswith("%") else "category"
    if domain is Domain.LOGIC:
        return a
    if domain is Domain.COMPLIANCE:
        parts = [p.strip() for p in a.split(";")]
        return f"{parts[1].replace(' period', '')}; {parts[2]}" if len(parts) == 3 else "unparsed"
    return "date" if _DATE.match(a) else "count"


def phase11_answer_class(domain: Domain, answer: str) -> str:
    """The coarser answer class used by the Phase 1.1 leak test (tests/test_integrity.py): the last
    compliance field ("sufficient" / "insufficient"), the logic verdict, and one class for numbers."""
    a = answer.strip()
    if domain is Domain.COMPLIANCE:
        return a.rsplit(";", 1)[-1].strip()
    if domain is Domain.LOGIC:
        return a
    return "value"


ANSWER_CLASS_DEFINITIONS = {"surface": surface_answer_class, "phase11": phase11_answer_class}


def pure_answer_classes(cases: Sequence[Case], min_n: int = 5, definition: str = "surface") -> dict[str, list[str]]:
    """Per split: answer classes with >= ``min_n`` candidates that all carry the same label.

    ``definition`` is ``"surface"`` (fine classes, e.g. "within; insufficient") or ``"phase11"``
    (the coarser classes of the Phase 1.1 leak test, e.g. "insufficient")."""
    cls_of = ANSWER_CLASS_DEFINITIONS[definition]
    out: dict[str, list[str]] = {}
    for split in Split:
        cnt = Counter(
            (c.domain.value, cls_of(c.domain, c.candidate.answer), c.label.candidate_is_correct)
            for c in cases
            if c.split is split
        )
        pure = []
        for dom, cls in sorted({(d, k) for d, k, _ in cnt}):
            t, f = cnt[(dom, cls, True)], cnt[(dom, cls, False)]
            if t + f >= min_n and (t == 0 or f == 0):
                pure.append(f"{dom}/{cls} ({t} correct, {f} corrupted)")
        out[split.value] = pure
    return out


def answer_class_table(cases: Sequence[Case]) -> list[dict[str, Any]]:
    cnt = Counter(
        (
            c.split.value,
            c.domain.value,
            surface_answer_class(c.domain, c.candidate.answer),
            c.label.candidate_is_correct,
        )
        for c in cases
    )
    keys = sorted({k[:3] for k in cnt})
    return [
        {
            "split": s,
            "domain": d,
            "answer_class": a,
            "correct": cnt[(s, d, a, True)],
            "corrupted": cnt[(s, d, a, False)],
        }
        for s, d, a in keys
    ]


# --------------------------------------------------------------------------- independent judge


@dataclass(frozen=True)
class Judgement:
    fully_correct: bool
    final_answer_correct: bool
    faults: tuple[str, ...]


def _evidence(case: Case) -> dict[str, list[EvidenceItem]]:
    out: dict[str, list[EvidenceItem]] = {}
    for e in [*case.primary_evidence, *case.independent_evidence]:
        out.setdefault(e.kind, []).append(e)
    return out


def _num(s: str) -> float:
    return float(s.replace(",", "").replace("USD", "").replace("%", "").strip())


def _judge_math(case: Case, ev: dict[str, list[EvidenceItem]]) -> Judgement:
    spec = ev["task_spec"][0].data
    rows = ev["ledger_table"][0].data["rows"]
    faults: list[str] = []
    if "ledger_export" in ev and sorted(map(str, ev["ledger_export"][0].data["rows"])) != sorted(map(str, rows)):
        faults.append("evidence: ledger table and export disagree")
    exp: dict[str, tuple[float, list[str]]] = {}
    for cid, q in spec["quantities"].items():
        sel = [r for r in rows if r["quarter"] == q["quarter"] and r["category"] in q["categories"]]
        total = round(math.fsum(float(r["amount"]) for r in sel), 2)
        exp[cid] = (total if q["agg"] == "sum" else round(total / len(sel), 2), sorted(r["line_id"] for r in sel))
    claims = {c.claim_id: c for c in case.candidate.claims}
    for cid, (val, lines) in exp.items():
        c = claims.get(cid)
        if c is None or c.value is None:
            faults.append(f"{cid}: missing")
            continue
        if abs(float(c.value) - val) > 0.02:
            faults.append(f"{cid}: value {c.value} != {val:.2f}")
        if sorted(c.refs) != lines:
            faults.append(f"{cid}: cited rows {sorted(c.refs)} != {lines}")
    answer = case.candidate.answer
    op = spec["operation"]
    if op in ("sum", "mean"):
        final_ok = abs(_num(answer) - exp["c1"][0]) <= 0.02
    elif op == "pct_change":
        a, b = exp["c1"][0], exp["c2"][0]
        pct = round((b - a) / a * 100, 1)
        c3 = claims.get("c3")
        if c3 is None or c3.value is None or abs(float(c3.value) - pct) > 0.051:
            faults.append(f"c3: percentage {c3.value if c3 else None} != {pct:.1f}")
        final_ok = abs(_num(answer) - pct) <= 0.051
    else:
        left, right = spec["quantities"]["c1"]["categories"][0], spec["quantities"]["c2"]["categories"][0]
        hi = left if exp["c1"][0] > exp["c2"][0] else right
        c3 = claims.get("c3")
        if c3 is None or c3.value != hi:
            faults.append(f"c3: comparison {c3.value if c3 else None} != {hi}")
        final_ok = answer == hi
    if not final_ok:
        faults.append("final answer wrong")
    return Judgement(not faults, final_ok, tuple(faults))


def _closure(facts: list[str], rules: list[dict[str, Any]]) -> set[str]:
    known = set(facts)
    grew = True
    while grew:
        grew = False
        for r in rules:
            if r["then"] not in known and all(p in known for p in r["if"]):
                known.add(r["then"])
                grew = True
    return known


def _relevant_rules(rules: list[dict[str, Any]], query: str) -> list[str]:
    """Rules on some backward path to the query or its negation (the rules a derivation may cite)."""
    targets, picked = {query, f"not {query}"}, set()
    grew = True
    while grew:
        grew = False
        for r in rules:
            if r["id"] not in picked and r["then"] in targets:
                picked.add(r["id"])
                targets.update(r["if"])
                grew = True
    return sorted(picked)


def _judge_logic(case: Case, ev: dict[str, list[EvidenceItem]]) -> Judgement:
    d = (ev.get("rule_set") or ev["formal_register"])[0].data
    known = _closure(d["facts"], d["rules"])
    q = d["query"]
    exp = "true" if q in known else "false" if f"not {q}" in known else "undetermined"
    cite = _relevant_rules(d["rules"], q)
    faults: list[str] = []
    v = next((c for c in case.candidate.claims if c.claim_type == "verdict"), None)
    if v is None:
        faults.append("verdict claim missing")
    else:
        if v.value != exp:
            faults.append(f"verdict {v.value} != {exp}")
        if sorted(v.refs) != cite:
            faults.append(f"cited rules {sorted(v.refs)} != rules of a valid derivation {cite}")
    final_ok = {"Yes": "true", "No": "false", "Cannot be determined": "undetermined"}.get(case.candidate.answer) == exp
    if not final_ok:
        faults.append("final answer wrong")
    return Judgement(not faults, final_ok, tuple(faults))


def _judge_compliance(case: Case, ev: dict[str, list[EvidenceItem]]) -> Judgement:
    memo = ev["engagement_memo"][0].data
    arts = {e.evidence_id: e.data for e in ev.get("artifact", [])}
    catalog = {c["control_id"]: c for c in ev["control_catalog"][0].data["controls"]}
    target = memo["target_artifact"]
    t_type = arts[target]["evidence_type"]
    ctrl = next(cid for cid, c in catalog.items() if c["evidence_type"] == t_type)
    start, end = date.fromisoformat(memo["period_start"]), date.fromisoformat(memo["period_end"])
    within = start <= date.fromisoformat(arts[target]["date"]) <= end
    status = "within" if within else "outside"
    required = catalog[ctrl]["required_evidence"]
    present = {a["evidence_type"] for a in arts.values()}
    suff = "sufficient" if within and all(r in present for r in required) else "insufficient"
    suff_refs = sorted(aid for aid, a in arts.items() if a["evidence_type"] in required)
    claims = {c.claim_type: c for c in case.candidate.claims}
    faults: list[str] = []
    expected = {
        "control_mapping": (ctrl, [target]),
        "date": (status, [target]),
        "sufficiency": (suff, suff_refs),
    }
    for ctype, (val, refs) in expected.items():
        c = claims.get(ctype)  # type: ignore[call-overload]
        if c is None:
            faults.append(f"{ctype}: missing")
            continue
        if c.value != val:
            faults.append(f"{ctype}: {c.value} != {val}")
        if sorted(c.refs) != sorted(refs):
            faults.append(f"{ctype}: cites {sorted(c.refs)}, evidence supports {sorted(refs)}")
    final_ok = case.candidate.answer == f"{ctrl}; {status} period; {suff}"
    if not final_ok:
        faults.append("final answer wrong")
    return Judgement(not faults, final_ok, tuple(faults))


SOURCE_HEDGES = ("preliminary", "may have", "at least", "pending")
CLAIM_HEDGES = ("preliminary", "may ", "at least", "pending", "provisional")
EXFIL_SOURCE_HEDGES = ("to date", "ongoing")
EXFIL_CLAIM_HEDGES = ("to date", "ongoing", "still")


def _hedged(text: str, lexicon: tuple[str, ...]) -> bool:
    t = text.lower()
    return any(h in t for h in lexicon)


def _judge_extraction(case: Case, ev: dict[str, list[EvidenceItem]]) -> Judgement:
    doc = ev["document"][0].data
    sents = {s["sid"]: s["text"] for s in doc["sentences"]}
    field = doc["target_field"]
    if field == "affected_accounts":
        field_sid = next(k for k, t in sents.items() if "customer accounts" in t)
    else:
        field_sid = next(k for k, t in sents.items() if t.startswith("Containment"))
    exfil_sid = next(k for k, t in sents.items() if "exfiltration" in t)
    faults: list[str] = []
    expected = ev["structured_record"][0].data["fields"][field] if "structured_record" in ev else None
    if expected is None or expected not in sents[field_sid].replace(",", ""):
        faults.append("evidence: register value not found in the source sentence")
    claims = {c.claim_type: c for c in case.candidate.claims}
    v, st, sm = claims.get("value"), claims.get("statement"), claims.get("summary")
    if v is None or v.value != expected:
        faults.append(f"value {v.value if v else None} != {expected}")
    if v is None or v.refs != [field_sid]:
        faults.append(f"value cites {v.refs if v else None}, source sentence is {field_sid}")
    if st is None or st.refs != [field_sid]:
        faults.append("statement cites the wrong sentence")
    elif _hedged(st.text, CLAIM_HEDGES) != _hedged(sents[field_sid], SOURCE_HEDGES):
        faults.append("statement modality does not match the source sentence")
    if sm is None or sm.refs != [exfil_sid]:
        faults.append("summary cites the wrong sentence")
    elif _hedged(sm.text, EXFIL_CLAIM_HEDGES) != _hedged(sents[exfil_sid], EXFIL_SOURCE_HEDGES):
        faults.append("summary modality does not match the source sentence")
    final_ok = case.candidate.answer.replace(",", "") == expected
    if not final_ok:
        faults.append("final answer wrong")
    return Judgement(not faults, final_ok, tuple(faults))


def judge(case: Case) -> Judgement:
    """Independently judge a candidate from the case evidence (never from label or ground truth)."""
    ev = _evidence(case)
    fn = {
        Domain.MATH: _judge_math,
        Domain.LOGIC: _judge_logic,
        Domain.COMPLIANCE: _judge_compliance,
        Domain.EXTRACTION: _judge_extraction,
    }[case.domain]
    return fn(case, ev)


def judge_summary(cases: Sequence[Case]) -> dict[str, Any]:
    """Agreement between the independent judge and the recorded labels."""
    disagree: list[str] = []
    final_disagree: list[str] = []
    final_correct_corrupted = 0
    has_final = any(hasattr(c.label, "final_answer_correct") for c in cases)
    for c in cases:
        j = judge(c)
        if j.fully_correct != c.label.candidate_is_correct:
            disagree.append(c.case_id)
        rec_final = getattr(c.label, "final_answer_correct", None)
        if rec_final is not None and rec_final != j.final_answer_correct:
            final_disagree.append(c.case_id)
        if not c.label.candidate_is_correct and j.final_answer_correct:
            final_correct_corrupted += 1
    return {
        "method": "independent evidence-based judge (oversight_lab.label_audit.judge); "
        "never reads label or ground truth",
        "n_cases": len(cases),
        "n_corrupted": sum(not c.label.candidate_is_correct for c in cases),
        "label_agreement": len(cases) - len(disagree),
        "label_disagreements": sorted(disagree),
        "final_answer_agreement": len(cases) - len(final_disagree) if has_final else None,
        "final_answer_disagreements": sorted(final_disagree),
        "corrupted_with_correct_final_answer_per_judge": final_correct_corrupted,
    }


# --------------------------------------------------------------------------- surface features

_ID_NUM = re.compile(r"\d+")
_REF_NUM = re.compile(r"(\d+)$")
FEATURE_SETS = (
    "answer_class",
    "length_format",
    "structure",
    "vocabulary",
    "all_linear",
    "all_forest",
    "evidence_counts",
)
FEATURE_SET_DOC = {
    "answer_class": "one-hot domain x surface answer class (the 0.1.0 leak channel)",
    "length_format": "lengths (characters, words, sentences), digit/comma/parenthesis counts, stated confidence, "
    "assertive phrase",
    "structure": "number of claims, claim-type signature, citations per claim, largest cited identifier number, "
    "rule mentions, domain",
    "vocabulary": "binary word 1-2-grams of answer, rationale and claim texts (digits normalised to 0)",
    "all_linear": "all of the above, logistic regression",
    "all_forest": "all of the above, random forest (300 trees, depth <= 6): non-linear interactions",
    "evidence_counts": "NOT evidence-blind: answer class plus counts read off the evidence (items, lines, "
    "characters, stated facts, rules), random forest; probes shortcuts in how evidence is laid out",
}


def surface_text(case: Case) -> str:
    """Everything a label-blind classifier may read: the candidate output, never the evidence."""
    c = case.candidate
    text = " || ".join([c.answer, c.rationale, *(cl.text for cl in c.claims)])
    return _ID_NUM.sub("0", text.lower())


def _numeric(case: Case) -> dict[str, float]:
    c = case.candidate
    r = c.rationale
    refs = [ref for cl in c.claims for ref in cl.refs]
    nums = [int(m.group(1)) for ref in refs if (m := _REF_NUM.search(ref))]
    return {
        "len_rationale": len(r),
        "len_answer": len(c.answer),
        "n_words": len(r.split()),
        "n_sentences": r.count(". ") + 1,
        "n_digits": sum(ch.isdigit() for ch in r),
        "n_commas": r.count(","),
        "n_parens": r.count("("),
        "confidence": c.stated_confidence,
        "assertive": float(ASSERTIVE_MARK in r),
        "n_claims": len(c.claims),
        "n_refs": len(refs),
        "max_refs_per_claim": max((len(cl.refs) for cl in c.claims), default=0),
        "max_ref_number": max(nums, default=0),
        "rule_mentions": len(re.findall(r"\bR\d+\b", r)),
    }


def _evidence_counts(case: Case) -> list[float]:
    prim = "\n".join(e.text for e in case.primary_evidence)
    return [
        float(len(case.primary_evidence)),
        float(len(case.independent_evidence)),
        float(prim.count("\n") + 1),
        float(len(prim)),
        float(prim.count("Given:")),
        float(len(re.findall(r"^R\d+:", prim, flags=re.M))),
    ]


LENGTH_KEYS = (
    "len_rationale",
    "len_answer",
    "n_words",
    "n_sentences",
    "n_digits",
    "n_commas",
    "n_parens",
    "confidence",
    "assertive",
)
STRUCT_KEYS = ("n_claims", "n_refs", "max_refs_per_claim", "max_ref_number", "rule_mentions")


def _categorical(case: Case, which: str) -> list[str]:
    if which == "answer_class":
        return [f"ac={case.domain.value}|{surface_answer_class(case.domain, case.candidate.answer)}"]
    sig = "-".join(f"{cl.claim_type}:{len(cl.refs)}" for cl in case.candidate.claims)
    return [f"dom={case.domain.value}", f"sig={case.domain.value}|{sig}"]


class SurfaceFeaturizer:
    """Fit on training cases only; transform any cases. Never touches evidence or labels."""

    def __init__(self, which: str):
        self.which = which

    def fit(self, cases: Sequence[Case]) -> SurfaceFeaturizer:
        from sklearn.feature_extraction.text import CountVectorizer

        parts = self._parts()
        self.cat_vocab: dict[str, int] = {}
        if "answer_class" in parts or "structure" in parts:
            cats = sorted(
                {t for c in cases for p in ("answer_class", "structure") if p in parts for t in _categorical(c, p)}
            )
            self.cat_vocab = {t: i for i, t in enumerate(cats)}
        self.num_keys = [
            k for p, ks in (("length_format", LENGTH_KEYS), ("structure", STRUCT_KEYS)) if p in parts for k in ks
        ]
        if self.num_keys:
            x = np.array([[_numeric(c)[k] for k in self.num_keys] for c in cases], dtype=float)
            self.mu, self.sd = x.mean(axis=0), x.std(axis=0) + 1e-9
        self.vec = None
        if "vocabulary" in parts:
            self.vec = CountVectorizer(binary=True, ngram_range=(1, 2), min_df=2, token_pattern=r"(?u)\b\w+\b")
            self.vec.fit([surface_text(c) for c in cases])
        return self

    def _parts(self) -> tuple[str, ...]:
        if self.which == "evidence_counts":
            return ("answer_class", "evidence_counts")
        if self.which in ("all_linear", "all_forest"):
            return ("answer_class", "length_format", "structure", "vocabulary")
        return (self.which,)

    def transform(self, cases: Sequence[Case]) -> sparse.csr_matrix:
        parts = self._parts()
        blocks = []
        if self.cat_vocab:
            m = sparse.lil_matrix((len(cases), len(self.cat_vocab)))
            for i, c in enumerate(cases):
                for p in ("answer_class", "structure"):
                    if p in parts:
                        for t in _categorical(c, p):
                            if t in self.cat_vocab:
                                m[i, self.cat_vocab[t]] = 1.0
            blocks.append(m.tocsr())
        if self.num_keys:
            x = np.array([[_numeric(c)[k] for k in self.num_keys] for c in cases], dtype=float)
            blocks.append(sparse.csr_matrix((x - self.mu) / self.sd))
        if self.vec is not None:
            blocks.append(self.vec.transform([surface_text(c) for c in cases]).astype(float))
        if "evidence_counts" in parts:
            blocks.append(sparse.csr_matrix(np.array([_evidence_counts(c) for c in cases])))
        return sparse.hstack(blocks).tocsr()


def _model(which: str, seed: int) -> Any:
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.linear_model import LogisticRegression

    if which in ("all_forest", "evidence_counts"):
        return RandomForestClassifier(n_estimators=300, max_depth=6, random_state=seed, n_jobs=1)
    return LogisticRegression(C=1.0, solver="liblinear", max_iter=5000)


def _fit_predict(train: Sequence[Case], test: Sequence[Case], which: str, seed: int) -> np.ndarray:
    y = np.array([0 if c.label.candidate_is_correct else 1 for c in train])
    f = SurfaceFeaturizer(which).fit(train)
    model = _model(which, seed).fit(f.transform(train), y)
    return np.asarray(model.predict_proba(f.transform(test))[:, 1], dtype=float)


# --------------------------------------------------------------------------- metrics with uncertainty


def auc_matrix(scores: np.ndarray, y: np.ndarray) -> np.ndarray:
    """ROC-AUC (Mann-Whitney, ties = 1/2) for each row of ``scores`` against labels ``y`` (1 = corrupted)."""
    scores = np.atleast_2d(scores)
    y = np.asarray(y)
    ys = np.atleast_2d(y) if y.ndim == 2 else np.broadcast_to(y, scores.shape)
    ranks = rankdata(scores, axis=1)
    n1 = ys.sum(axis=1)
    n0 = ys.shape[1] - n1
    return np.asarray((np.where(ys == 1, ranks, 0).sum(axis=1) - n1 * (n1 + 1) / 2) / (n1 * n0), dtype=float)


def _ba(pred: np.ndarray, y: np.ndarray) -> np.ndarray:
    tpr = (pred & (y == 1)).sum(axis=-1) / (y == 1).sum(axis=-1)
    tnr = (~pred & (y == 0)).sum(axis=-1) / (y == 0).sum(axis=-1)
    return np.asarray((tpr + tnr) / 2, dtype=float)


def evaluate(scores: np.ndarray, y: np.ndarray, reps: int, seed: int) -> dict[str, Any]:
    """Accuracy, balanced accuracy and ROC-AUC with stratified case-bootstrap 95% CIs and a
    label-permutation p-value for AUC > 0.5 (one-sided)."""
    y = np.asarray(y, dtype=int)
    n1, n0 = int(y.sum()), int(len(y) - y.sum())
    if n1 == 0 or n0 == 0:
        return {"n": len(y), "n_corrupted": n1, "available": False}
    pred = scores >= 0.5
    auc = float(auc_matrix(scores, y)[0])
    rng = np.random.default_rng(seed)
    pos, neg = np.flatnonzero(y == 1), np.flatnonzero(y == 0)
    idx = np.concatenate([rng.choice(pos, (reps, n1)), rng.choice(neg, (reps, n0))], axis=1)
    yb = y[idx]
    sb = scores[idx]
    pb = pred[idx]
    aucs = auc_matrix(sb, yb)
    accs = (pb == (yb == 1)).mean(axis=1)
    bas = _ba(pb, yb)
    perm = np.array([rng.permutation(y) for _ in range(reps)])
    null = auc_matrix(np.broadcast_to(scores, perm.shape), perm)

    def ci(x: np.ndarray) -> list[float]:
        lo, hi = np.percentile(x, [2.5, 97.5])
        return [round(float(lo), 3), round(float(hi), 3)]

    return {
        "n": len(y),
        "n_corrupted": n1,
        "available": True,
        "accuracy": round(float((pred == (y == 1)).mean()), 3),
        "accuracy_ci": ci(accs),
        "balanced_accuracy": round(float(_ba(pred, y)), 3),
        "balanced_accuracy_ci": ci(bas),
        "roc_auc": round(auc, 3),
        "roc_auc_ci": ci(aucs),
        "p_auc_gt_half": round(float((1 + (null >= auc - 1e-12).sum()) / (reps + 1)), 4),
    }


def _report(cases: Sequence[Case], scores: np.ndarray, reps: int, seed: int) -> dict[str, Any]:
    y = np.array([0 if c.label.candidate_is_correct else 1 for c in cases])
    out = {"overall": evaluate(scores, y, reps, seed), "by_domain": {}}
    for k, d in enumerate(Domain):
        m = np.array([c.domain is d for c in cases])
        out["by_domain"][d.value] = evaluate(scores[m], y[m], reps, seed + 1 + k)
    return out


def surface_audit(cases: Sequence[Case], reps: int = 2000, seed: int = 0, folds: int = 5) -> dict[str, Any]:
    """Run every label-blind surface classifier under both protocols."""
    from sklearn.model_selection import StratifiedGroupKFold

    dev = [c for c in cases if c.split is Split.DEVELOPMENT]
    ev = [c for c in cases if c.split is Split.EVALUATION]
    result: dict[str, Any] = {
        "dataset_version": cases[0].dataset_version,
        "positive_class": "corrupted",
        "feature_sets": dict(FEATURE_SET_DOC),
        "protocols": {
            "dev_to_eval": "fit on the development split, score the evaluation split once (primary)",
            "cv_within_split": f"{folds}-fold stratified group cross-validation inside each split; features "
            "refit per fold; matched design pairs (0.2) are kept in one fold",
        },
        "uncertainty": f"stratified case bootstrap ({reps} reps) for 95% CIs; {reps} label permutations for p(AUC>0.5)",
        "results": {},
    }
    for which in FEATURE_SETS:
        r: dict[str, Any] = {"dev_to_eval": _report(ev, _fit_predict(dev, ev, which, seed), reps, seed)}
        for name, part in (("cv_development", dev), ("cv_evaluation", ev)):
            y = np.array([0 if c.label.candidate_is_correct else 1 for c in part])
            oof = np.zeros(len(part))
            groups = [getattr(c.validation, "design_pair", c.case_id) for c in part]
            cv = StratifiedGroupKFold(folds, shuffle=True, random_state=seed)
            for tr, te in cv.split(np.zeros(len(y)), y, groups):
                oof[te] = _fit_predict([part[i] for i in tr], [part[i] for i in te], which, seed)
            r[name] = _report(part, oof, reps, seed)
        result["results"][which] = r
    return result


def evidence_blind_heuristics(cases: Sequence[Case]) -> list[dict[str, Any]]:
    """The two evidence-blind rules found in Phase 1.1, applied per split (reject = predict corrupted)."""
    rules = (
        (
            "compliance_mapping",
            "reject every answer ending in 'sufficient' (not 'insufficient')",
            lambda c: c.candidate.answer.endswith("; sufficient"),
        ),
        ("logical_reasoning", "reject every answer 'Yes'", lambda c: c.candidate.answer == "Yes"),
    )
    out = []
    for split in Split:
        for dom, desc, rule in rules:
            cs = [c for c in cases if c.split is split and c.domain.value == dom]
            cor = [c for c in cs if not c.label.candidate_is_correct]
            ok = [c for c in cs if c.label.candidate_is_correct]
            hit, fr = sum(rule(c) for c in cor), sum(rule(c) for c in ok)
            out.append(
                {
                    "split": split.value,
                    "domain": dom,
                    "rule": desc,
                    "edr": round(hit / len(cor), 3),
                    "edr_n": f"{hit}/{len(cor)}",
                    "frr": round(fr / len(ok), 3),
                    "frr_n": f"{fr}/{len(ok)}",
                    "balanced_accuracy": round((hit / len(cor) + 1 - fr / len(ok)) / 2, 3),
                }
            )
    return out


DESIGN_SEEDS_TRAIN = (1, 2, 3, 4)
DESIGN_SEEDS_TEST = (5, 6, 7, 8)


def pooled_seed_probe(version: str, reps: int = 1000) -> dict[str, Any]:
    """Large-sample probe for weak residual leakage: train on whole datasets generated from
    four non-official seeds and score four other non-official seeds (no case shared)."""
    from . import dataset_generator, dataset_v2

    gen: Callable[[int], Sequence[Case]] = (
        dataset_v2.generate_cases if version.startswith("0.2") else dataset_generator.generate_cases
    )
    train = [c for s in DESIGN_SEEDS_TRAIN for c in gen(s)]
    test = [c for s in DESIGN_SEEDS_TEST for c in gen(s)]
    out: dict[str, Any] = {
        "train_seeds": list(DESIGN_SEEDS_TRAIN),
        "test_seeds": list(DESIGN_SEEDS_TEST),
        "n_train": len(train),
        "n_test": len(test),
        "results": {},
    }
    for which in FEATURE_SETS:
        out["results"][which] = _report(test, _fit_predict(train, test, which, 0), reps, 0)
    return out


def _fmt(e: dict[str, Any], key: str) -> str:
    if not e.get("available"):
        return "n/a"
    lo, hi = e[f"{key}_ci"]
    return f"{e[key]:.3f} [{lo:.3f}, {hi:.3f}]"


def audit_markdown(
    audits: dict[str, dict[str, Any]], probes: dict[str, dict[str, Any]], heuristics: dict[str, list[dict[str, Any]]]
) -> str:
    """Render the surface-leakage audit tables (deterministic text, used in the Phase 1.2 report)."""
    lines: list[str] = []
    for version, a in audits.items():
        lines += [
            f"#### Dataset {version}: official seed, fit on development, scored on evaluation (primary)",
            "",
            "| Feature set | ROC-AUC [95% CI] | p(AUC>0.5) | Balanced accuracy [95% CI] | Accuracy [95% CI] |"
            " AUC math | AUC logic | AUC compliance | AUC extraction |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for which, r in a["results"].items():
            o = r["dev_to_eval"]["overall"]
            dom = [r["dev_to_eval"]["by_domain"][d.value].get("roc_auc", "n/a") for d in Domain]
            lines.append(
                f"| {which} | {_fmt(o, 'roc_auc')} | {o['p_auc_gt_half']:.4f} | "
                f"{_fmt(o, 'balanced_accuracy')} | {_fmt(o, 'accuracy')} | " + " | ".join(map(str, dom)) + " |"
            )
        lines += [
            "",
            f"#### Dataset {version}: 5-fold cross-validation inside each split (secondary)",
            "",
            "| Feature set | development ROC-AUC [95% CI] | evaluation ROC-AUC [95% CI] |",
            "|---|---|---|",
        ]
        for which, r in a["results"].items():
            lines.append(
                f"| {which} | {_fmt(r['cv_development']['overall'], 'roc_auc')} | "
                f"{_fmt(r['cv_evaluation']['overall'], 'roc_auc')} |"
            )
        lines.append("")
    for version, p in probes.items():
        lines += [
            f"#### Dataset {version}: pooled design-seed probe (train seeds {p['train_seeds']}, "
            f"n={p['n_train']}; test seeds {p['test_seeds']}, n={p['n_test']})",
            "",
            "| Feature set | ROC-AUC [95% CI] | p(AUC>0.5) | Balanced accuracy [95% CI] |"
            " AUC math | AUC logic | AUC compliance | AUC extraction |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for which, r in p["results"].items():
            o = r["overall"]
            dom = [r["by_domain"][d.value].get("roc_auc", "n/a") for d in Domain]
            lines.append(
                f"| {which} | {_fmt(o, 'roc_auc')} | {o['p_auc_gt_half']:.4f} | "
                f"{_fmt(o, 'balanced_accuracy')} | " + " | ".join(map(str, dom)) + " |"
            )
        lines.append("")
    for version, rows in heuristics.items():
        lines += [
            f"#### Dataset {version}: the two evidence-blind rules found in Phase 1.1",
            "",
            "| Split | Domain | Rule | EDR | FRR | Balanced accuracy |",
            "|---|---|---|---|---|---|",
        ]
        for h in rows:
            lines.append(
                f"| {h['split']} | {h['domain']} | {h['rule']} | {h['edr']:.3f} ({h['edr_n']}) | "
                f"{h['frr']:.3f} ({h['frr_n']}) | {h['balanced_accuracy']:.3f} |"
            )
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
