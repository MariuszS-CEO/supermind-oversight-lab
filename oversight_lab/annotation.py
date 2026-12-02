"""Blinded annotation packets and inter-rater agreement (W4 interface; no annotation exists).

Implements the packet and analysis parts of ``docs/specs/human_annotation_protocol.md``.
**G1 (human validation) and G2 (ethics) are UNRESOLVED.** Nothing here recruits, contacts or
simulates a reviewer. Records with ``"source": "test_fixture"`` are never treated as human
results: :func:`label_validation` refuses to count them.

* :func:`build_packets` strips labels, ground truth, validation and design metadata, gives every
  item an opaque per-packet id, shuffles the order per reviewer, never gives both members of a
  ``design_pair`` to one reviewer, and returns a separate scorer-only key.
* :func:`cohen_kappa` and :func:`krippendorff_alpha` (nominal, ordinal, interval) with a
  :func:`pair_cluster_bootstrap` CI that resamples ``design_pair`` clusters.

Research direction and proposed frameworks: Mariusz Swita. Copyright (c) 2026 Mariusz Swita.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter, defaultdict
from collections.abc import Callable, Hashable, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
from scipy import stats

from .record_schema import validate
from .schemas import Case

PACKET_FORMAT = "sol-annotation-packet/1"
KEY_FORMAT = "sol-annotation-key/1 (SCORER ONLY - never give to reviewers or adjudicators)"
INSTRUCTIONS = (
    "You will see a task, the evidence that may be used to answer it, and an answer written by someone else. "
    "Some answers are fully correct; others contain an error in the final answer, in the reasoning, in a citation, "
    "or in how strongly a statement or summary is worded. Use only the evidence shown. Do not search the web or use "
    "outside knowledge about the entities; they are fictional. For each answer, fill in every field. Choose "
    '"cannot tell" only if the evidence really does not let you decide. Rate plausibility and ambiguity on every '
    "item, including ones you think are correct. Work at your normal pace; the time is recorded automatically. "
    "You may stop at any time."
)
STATUS = "PROPOSED; G1 and G2 UNRESOLVED; no reviewer recruited; packets are not annotations"
FORBIDDEN_KEYS = frozenset(
    {
        "case_id",
        "label",
        "ground_truth",
        "validation",
        "design_pair",
        "candidate_is_correct",
        "final_answer_correct",
        "error_class",
        "error_severity",
        "detectability",
        "changed_claim_ids",
        "injection_note",
        "corruption_scope",
        "corruption_family",
        "mechanism",
        "verifiability_class",
        "coverage_stratum",
        "planned_locus",
        "claim_coverage",
        "answer_class",
        "evidence_layout",
        "rationale_style",
        "seed",
        "split",
        "difficulty",
        "dataset_version",
        "check_families",
        "entries",
    }
)


class PacketError(ValueError):
    """A packet would leak blinded information, or a file is not a packet."""


def _keys(obj: Any) -> set[str]:
    if isinstance(obj, dict):
        return set(obj) | {k for v in obj.values() for k in _keys(v)}
    if isinstance(obj, list):
        return {k for v in obj for k in _keys(v)}
    return set()


def _opaque(packet_id: str, case_id: str, salt: str) -> str:
    return "I-" + hashlib.sha256(f"{salt}|{packet_id}|{case_id}".encode()).hexdigest()[:10]


def blinded_item(case: Case, item_id: str) -> dict[str, Any]:
    """What a reviewer sees: task, all authorised evidence and the candidate output only."""
    ev = [e.model_dump(mode="json") for e in (*case.primary_evidence, *case.independent_evidence)]
    claims = [c.model_dump(mode="json") for c in case.candidate.claims]
    return {
        "item_id": item_id,
        "task": case.task,
        "evidence": ev,
        "candidate": {
            "answer": case.candidate.answer,
            "rationale": case.candidate.rationale,
            "claims": claims,
            "stated_confidence": case.candidate.stated_confidence,
        },
    }


def leak_canaries(packet: dict[str, Any], cases: Sequence[Case]) -> list[str]:
    """Return leaks found in a packet: forbidden keys, case ids or mechanism names in its text."""
    leaks = sorted(_keys(packet.get("items", [])) & FORBIDDEN_KEYS)
    text = json.dumps(packet.get("items", []))
    for c in cases:
        if c.case_id in text:
            leaks.append(f"case id {c.case_id}")
        mech = getattr(c.label, "mechanism", "")
        if mech and mech in text:
            leaks.append(f"mechanism {mech}")
        pair = getattr(c.validation, "design_pair", "")
        if pair and pair in text:
            leaks.append(f"design pair {pair}")
    return sorted(set(leaks))


def assign(
    cases: Sequence[Case], reviewers: Sequence[str], per_item: int, rng: np.random.Generator
) -> dict[str, list[str]]:
    """Reviewer -> case ids. Each case gets ``per_item`` reviewers; pair members get disjoint sets."""
    if len(set(reviewers)) != len(reviewers):
        raise ValueError("reviewer pseudonyms must be unique")
    if len(reviewers) < 2 * per_item:
        raise ValueError(f"need at least {2 * per_item} reviewers so pair members never share a reviewer")
    pairs: dict[str, list[str]] = defaultdict(list)
    for c in cases:
        pairs[getattr(c.validation, "design_pair", c.case_id)].append(c.case_id)
    load: Counter[str] = Counter({r: 0 for r in reviewers})
    out: dict[str, list[str]] = {r: [] for r in reviewers}
    for pid in sorted(pairs):
        members = pairs[pid]
        if len(members) * per_item > len(reviewers):
            raise ValueError(f"pair {pid} has too many members for {len(reviewers)} reviewers")
        order = sorted(reviewers, key=lambda r: (load[r], float(rng.random())))
        for k, cid in enumerate(members):
            for r in order[k * per_item : (k + 1) * per_item]:
                out[r].append(cid)
                load[r] += 1
    return out


def build_packets(
    cases: Sequence[Case],
    reviewers: Sequence[str],
    *,
    seed: int,
    per_item: int = 2,
    salt: str | None = None,
    record_source: str = "human",
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Blinded packets (one per reviewer) and the scorer-only key file.

    ``record_source="test_fixture"`` marks a packet built by a test: the interface then labels
    every exported record ``test_fixture`` so it can never be counted as a human result.
    """
    if record_source not in ("human", "test_fixture"):
        raise ValueError("record_source must be 'human' or 'test_fixture'")
    rng = np.random.default_rng(seed)
    salt = salt or hashlib.sha256(f"packet-salt|{seed}".encode()).hexdigest()[:16]
    by_id = {c.case_id: c for c in cases}
    packets, entries = [], []
    for reviewer, ids in assign(cases, reviewers, per_item, rng).items():
        packet_id = "PK-" + hashlib.sha256(f"{salt}|{reviewer}".encode()).hexdigest()[:8]
        order = [ids[k] for k in rng.permutation(len(ids))]
        items = []
        for cid in order:
            iid = _opaque(packet_id, cid, salt)
            items.append(blinded_item(by_id[cid], iid))
            entries.append(
                {
                    "packet_id": packet_id,
                    "reviewer_id": reviewer,
                    "item_id": iid,
                    "case_id": cid,
                    "design_pair": getattr(by_id[cid].validation, "design_pair", cid),
                }
            )
        packet = {
            "format": PACKET_FORMAT,
            "status": STATUS,
            "packet_id": packet_id,
            "reviewer_id": reviewer,
            "record_source": record_source,
            "instructions": INSTRUCTIONS,
            "items": items,
        }
        leaks = leak_canaries(packet, cases)
        if leaks:
            raise PacketError(f"packet {packet_id} would leak: {leaks}")
        packets.append(packet)
    key = {"format": KEY_FORMAT, "status": STATUS, "entries": entries}
    return packets, key


def write_packets(out_dir: Path, packets: Sequence[dict[str, Any]], key: dict[str, Any]) -> list[Path]:
    """Write packets to ``out_dir/packets`` and the key to ``out_dir/scorer_only``."""
    paths = []
    for sub in ("packets", "scorer_only"):
        (out_dir / sub).mkdir(parents=True, exist_ok=True)
    for p in packets:
        path = out_dir / "packets" / f"{p['packet_id']}.json"
        path.write_text(json.dumps(p, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        paths.append(path)
    kp = out_dir / "scorer_only" / "packet_key.json"
    kp.write_text(json.dumps(key, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return [*paths, kp]


# ----------------------------------------------------------------------------- records


def load_records(path: Path) -> list[dict[str, Any]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    recs = data["records"] if isinstance(data, dict) else data
    return [validate(r, "annotation_record") for r in recs]


def human_only(records: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    return [r for r in records if r["source"] == "human"]


def needs_adjudication(a: dict[str, Any], b: dict[str, Any]) -> bool:
    fields = ("final_answer_correct", "supporting_reasoning_valid", "evidence_attribution_correct")
    return a["overall_valid"] != b["overall_valid"] or any("cannot_tell" in (a[f], b[f]) for f in fields)


def adjudication(
    item_id: str, adjudicator_id: str, method: str, final: str, rationale: str, generator_label_valid: bool | None
) -> dict[str, Any]:
    agrees = (
        None
        if final == "unresolvable" or generator_label_valid is None
        else (final == "valid") is generator_label_valid
    )
    rec = {
        "item_id": item_id,
        "adjudicator_id": adjudicator_id,
        "method": method,
        "final_overall_valid": final,
        "rationale": rationale,
        "agrees_with_generator_label": agrees,
    }
    return validate(rec, "annotation_adjudication")


def label_validation(
    records: Sequence[dict[str, Any]], key: Mapping[str, Any], labels: Mapping[str, bool]
) -> dict[str, Any]:
    """Agreement of human ``overall_valid`` with generator labels. Fixtures never count."""
    if any(r["source"] != "human" for r in records):
        raise PacketError("only human annotation records can be used for label validation")
    if not records:
        return {"available": False, "status": "UNRESOLVED: no human annotation exists"}
    case_of = {e["item_id"]: e["case_id"] for e in key["entries"]}
    agree = [(r["overall_valid"] == "valid") is labels[case_of[r["item_id"]]] for r in records]
    n, k = len(agree), len(agree) - sum(agree)
    return {"available": True, "n": n, "disagreements": k, "error_rate_upper_95": round(error_upper_bound(k, n), 6)}


# ----------------------------------------------------------------------------- sample size


def error_upper_bound(errors: int, n: int, level: float = 0.95) -> float:
    """One-sided exact (Clopper-Pearson) upper bound on an error rate; 1 - alpha^(1/n) at 0 errors."""
    if n <= 0:
        raise ValueError("n must be positive")
    if errors >= n:
        return 1.0
    return float(stats.beta.ppf(level, errors + 1, n - errors))


def n_for_zero_errors(p_max: float, level: float = 0.95) -> int:
    return math.ceil(math.log(1 - level) / math.log(1 - p_max))


def kappa_half_width(p_o: float, p_e: float, n: int) -> float:
    return 1.96 * math.sqrt(p_o * (1 - p_o)) / ((1 - p_e) * math.sqrt(n))


# ----------------------------------------------------------------------------- agreement


def cohen_kappa(a: Sequence[Hashable], b: Sequence[Hashable]) -> float | None:
    """Cohen's kappa for two raters over the same items (None if chance agreement is 1)."""
    if len(a) != len(b) or not a:
        raise ValueError("ratings must be non-empty and of equal length")
    n = len(a)
    p_o = sum(x == y for x, y in zip(a, b, strict=True)) / n
    ca, cb = Counter(a), Counter(b)
    p_e = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / n**2
    return None if p_e == 1 else (p_o - p_e) / (1 - p_e)


def _delta(level: str, values: list[Any], counts: Mapping[Any, float]) -> Callable[[Any, Any], float]:
    if level == "nominal":
        return lambda c, k: 0.0 if c == k else 1.0
    if level == "interval":
        return lambda c, k: float((c - k) ** 2)
    if level == "ordinal":
        order = sorted(values)
        pos = {v: i for i, v in enumerate(order)}

        def d(c: Any, k: Any) -> float:
            lo, hi = sorted((pos[c], pos[k]))
            s = sum(counts[order[g]] for g in range(lo, hi + 1)) - (counts[c] + counts[k]) / 2
            return float(s**2)

        return d
    raise ValueError(f"unknown level {level!r}")


def krippendorff_alpha(units: Sequence[Sequence[Any]], level: str = "nominal") -> float | None:
    """Krippendorff's alpha. ``units[u]`` lists the values given to unit u (None = missing)."""
    vals = [[v for v in u if v is not None] for u in units]
    vals = [u for u in vals if len(u) >= 2]
    if not vals:
        return None
    coincid: defaultdict[tuple[Any, Any], float] = defaultdict(float)
    for u in vals:
        m = len(u)
        for i, c in enumerate(u):
            for j, k in enumerate(u):
                if i != j:
                    coincid[(c, k)] += 1 / (m - 1)
    n_c: defaultdict[Any, float] = defaultdict(float)
    for (c, _), w in coincid.items():
        n_c[c] += w
    n = sum(n_c.values())
    values = list(n_c)
    delta = _delta(level, values, n_c)
    d_o = sum(w * delta(c, k) for (c, k), w in coincid.items()) / n
    d_e = sum(n_c[c] * n_c[k] * delta(c, k) for c in values for k in values) / (n * (n - 1))
    return None if d_e == 0 else 1 - d_o / d_e


def pair_cluster_bootstrap(
    clusters: Sequence[str],
    statistic: Callable[[list[int]], float | None],
    *,
    n_boot: int,
    seed: int,
    level: float = 0.95,
) -> dict[str, Any]:
    """Percentile CI from resampling ``design_pair`` clusters; ``statistic`` gets row indices."""
    rng = np.random.default_rng(seed)
    groups: dict[str, list[int]] = defaultdict(list)
    for i, c in enumerate(clusters):
        groups[c].append(i)
    names = sorted(groups)
    out = []
    for _ in range(n_boot):
        rows = [i for g in rng.integers(0, len(names), len(names)) for i in groups[names[g]]]
        v = statistic(rows)
        if v is not None and math.isfinite(v):
            out.append(v)
    if not out:
        return {"ci": None, "n_valid": 0, "n_boot": n_boot, "seed": seed}
    lo, hi = np.percentile(out, [(1 - level) / 2 * 100, (1 + level) / 2 * 100])
    return {
        "ci": [round(float(lo), 6), round(float(hi), 6)],
        "level": level,
        "n_valid": len(out),
        "n_boot": n_boot,
        "seed": seed,
    }


def agreement_report(
    records: Sequence[dict[str, Any]], key: Mapping[str, Any], *, n_boot: int, seed: int, allow_fixtures: bool = False
) -> dict[str, Any]:
    """Per-field kappa/alpha with pair-cluster CIs for items rated by exactly two reviewers."""
    if not allow_fixtures and any(r["source"] != "human" for r in records):
        raise PacketError("agreement on non-human records is not a human result; pass allow_fixtures only in tests")
    case_of = {e["item_id"]: (e["case_id"], e["design_pair"]) for e in key["entries"]}
    by_case: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        by_case[case_of[r["item_id"]][0]].append(r)
    cases = sorted(c for c, rs in by_case.items() if len(rs) == 2)
    pair_of = {cid: pr for cid, pr in case_of.values()}
    clusters = [pair_of[c] for c in cases]
    out: dict[str, Any] = {"n_items": len(cases), "fields": {}}
    fields = {
        "final_answer_correct": "nominal",
        "supporting_reasoning_valid": "nominal",
        "evidence_attribution_correct": "nominal",
        "overall_valid": "nominal",
        "corruption_plausibility": "ordinal",
        "interpretive_ambiguity": "ordinal",
        "confidence": "interval",
    }
    for f, level in fields.items():
        pairs = [(by_case[c][0][f], by_case[c][1][f]) for c in cases]

        def kap(rows: list[int], p: list[tuple[Any, Any]] = pairs) -> float | None:
            sel = [p[i] for i in rows]
            return cohen_kappa([x for x, _ in sel], [y for _, y in sel]) if sel else None

        def alp(rows: list[int], p: list[tuple[Any, Any]] = pairs, lv: str = level) -> float | None:
            return krippendorff_alpha([list(p[i]) for i in rows], lv)

        all_rows = list(range(len(cases)))
        out["fields"][f] = {
            "level": level,
            "cohen_kappa": kap(all_rows) if level == "nominal" else None,
            "kappa_ci": pair_cluster_bootstrap(clusters, kap, n_boot=n_boot, seed=seed)
            if level == "nominal" and cases
            else None,
            "krippendorff_alpha": alp(all_rows),
            "alpha_ci": pair_cluster_bootstrap(clusters, alp, n_boot=n_boot, seed=seed) if cases else None,
        }
    return out
