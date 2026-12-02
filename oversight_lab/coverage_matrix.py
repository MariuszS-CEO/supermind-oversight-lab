"""Claim-level coverage matrix for the deterministic verifier (Phase 1.3, W5).

The matrix is generated from code plus one mapping file, ``coverage_mapping.json``:

* ``claim_aspects`` assigns each (domain, claim type, aspect) a coverage class for verifier
  1.0.0 and names the check families and the check function that cover it;
* ``mechanism_loci`` maps every corruption mechanism of generators 2.0.0 and 3.0.0 to the
  claim aspect it changes.

Classes (``docs/specs/verifier_coverage_matrix_spec.md``): 1 deterministic and covered,
2 deterministic but not covered, 3 interpretive. Inability to detect is not verification.

Research direction and proposed frameworks: Mariusz Swita. Copyright (c) 2026 Mariusz Swita.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import independent_verifier
from .schemas import Claim, Domain

MAPPING_PATH = Path(__file__).with_name("coverage_mapping.json")
ASPECTS = ("value", "refs_exist", "refs_support")


class UnmappedMechanism(KeyError):
    """A generator mechanism has no row in the coverage mapping."""


@lru_cache(maxsize=1)
def mapping() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(MAPPING_PATH.read_text(encoding="utf-8"))
    return data


def aspect_table() -> dict[tuple[str, str, str], dict[str, Any]]:
    return {(r["domain"], r["claim_type"], r["aspect"]): r for r in mapping()["claim_aspects"]}


def aspect_class(domain: str, claim_type: str, aspect: str) -> int:
    """Coverage class of one claim aspect. Unknown aspects are treated as not covered (class 2)."""
    row = aspect_table().get((domain, claim_type, aspect))
    return int(row["class"]) if row else 2


def claim_aspects(claim: Claim) -> list[str]:
    """Aspects a claim has: always its value; its references only if it cites anything."""
    return ["value", "refs_exist", "refs_support"] if claim.refs else ["value"]


def claim_coverage(domain: str, claims: list[Claim]) -> list[dict[str, Any]]:
    return [
        {
            "claim_id": c.claim_id,
            "claim_type": c.claim_type,
            "aspects": {a: aspect_class(domain, c.claim_type, a) for a in claim_aspects(c)},
        }
        for c in claims
    ]


def mechanism_locus(domain: str, mechanism: str) -> dict[str, str]:
    try:
        return dict(mapping()["mechanism_loci"][domain][mechanism])
    except KeyError as exc:
        raise UnmappedMechanism(f"mechanism {mechanism!r} in {domain} has no coverage mapping") from exc


def mechanism_class(domain: str, mechanism: str) -> int:
    loc = mechanism_locus(domain, mechanism)
    return aspect_class(domain, loc["claim_type"], loc["aspect"])


def generator_mechanisms() -> dict[str, set[str]]:
    """Every corruption mechanism the 2.0.0 and 3.0.0 generators can produce, by domain."""
    from . import dataset_v2, dataset_v3

    out: dict[str, set[str]] = {d.value: set() for d in Domain}
    for d, by_class in dataset_v2.RECIPES.items():
        for recipes in by_class.values():
            out[d.value] |= {r.name for r in recipes}
    for d, names in dataset_v3.all_mechanisms().items():
        out[d.value] |= set(names)
    return out


def build_matrix() -> list[dict[str, Any]]:
    """Rows domain x claim type x aspect x mechanism. Raises if a mechanism is unmapped."""
    rows: list[dict[str, Any]] = []
    for domain, mechs in sorted(generator_mechanisms().items()):
        for mech in sorted(mechs):
            loc = mechanism_locus(domain, mech)
            row = aspect_table().get((domain, loc["claim_type"], loc["aspect"]))
            if row is None:
                raise UnmappedMechanism(f"{domain}/{mech}: locus {loc} has no claim-aspect row")
            fn = row["check_function"]
            if fn is not None and not callable(getattr(independent_verifier, fn, None)):
                raise UnmappedMechanism(f"{domain}/{mech}: check function {fn} does not exist in verifier 1.0.0")
            rows.append(
                {
                    "domain": domain,
                    "claim_type": loc["claim_type"],
                    "aspect": loc["aspect"],
                    "mechanism": mech,
                    "class": int(row["class"]),
                    "families": list(row["families"]),
                    "check_function": fn or "none",
                }
            )
    return rows


def matrix_markdown(rows: list[dict[str, Any]] | None = None) -> str:
    rows = build_matrix() if rows is None else rows
    out = [
        "| Domain | Claim type | Aspect | Mechanism | Class (verifier 1.0.0) | Check function (families) |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        fams = ", ".join(r["families"]) or "-"
        out.append(
            f"| {r['domain']} | {r['claim_type']} | {r['aspect']} | {r['mechanism']} | {r['class']} | "
            f"{r['check_function']} ({fams}) |"
        )
    return "\n".join(out) + "\n"


DOC_PATH = Path(__file__).resolve().parent.parent / "docs" / "verifier_coverage_matrix.md"


def v02_verdicts_v11() -> list[dict[str, Any]]:
    """Verifier 1.0.0 versus 1.1.0 verdicts on the committed Dataset 0.2 (primary + independent evidence)."""
    from collections import Counter

    from .dataset_generator import load_cases
    from .independent_verifier import verify
    from .schemas import EvidenceAccess, authorized_view
    from .verifier_v11 import verify_v11

    root = Path(__file__).resolve().parent.parent / "datasets" / "v0.2"
    cnt: Counter[tuple[str, str, str, str]] = Counter()
    for split in ("development", "evaluation"):
        for c in load_cases(root / split / f"{split}.jsonl"):
            v = authorized_view(c, EvidenceAccess.PRIMARY_AND_INDEPENDENT)
            label = "correct" if c.label.candidate_is_correct else "corrupted"
            cnt[(c.domain.value, label, verify(v).verdict, verify_v11(v).verdict)] += 1
    return [
        {"domain": d, "label": lab, "verdict_1_0_0": a, "verdict_1_1_0": b, "n": n}
        for (d, lab, a, b), n in sorted(cnt.items())
    ]


def matrix_document() -> str:
    """The generated ``docs/verifier_coverage_matrix.md`` (checked by a test and ``coverage-matrix --check``)."""
    rows = v02_verdicts_v11()
    lines = [
        "# Verifier coverage matrix (generated)",
        "",
        "**Research direction and proposed frameworks: Mariusz Swita.**",
        "Supermind Oversight Lab \u2014 Independent Research Initiative.",
        "Copyright (c) 2026 Mariusz Swita. No license has been granted; see [COPYRIGHT](../COPYRIGHT).",
        "",
        "Status: **PROPOSED** (Phase 1.3 step P2). Produced by `oversight-lab coverage-matrix` from the code "
        "(generator 2.0.0 and 3.0.0 mechanisms, verifier 1.0.0 check functions) and "
        "`oversight_lab/coverage_mapping.json`; do not edit by hand. Specification: "
        "[docs/specs/verifier_coverage_matrix_spec.md](specs/verifier_coverage_matrix_spec.md). A test fails if "
        "any generator mechanism has no row or a cited check function does not exist.",
        "",
        "## 1. Mechanism rows (verifier 1.0.0 checks; verifier 1.1.0 uses the same checks)",
        "",
        matrix_markdown().rstrip("\n"),
        "",
        "## 2. Verifier 1.0.0 versus 1.1.0 on the committed Dataset 0.2",
        "",
        "Primary + independent evidence, all 240 committed 0.2 cases (synthetic dataset). 1.1.0 "
        "changes only the outcome labels: every 1.0.0 `accept` becomes `accept_verified` or `accept_unverified`.",
        "",
        "| Domain | Label | 1.0.0 | 1.1.0 | n |",
        "|---|---|---|---|---|",
        *(f"| {r['domain']} | {r['label']} | {r['verdict_1_0_0']} | {r['verdict_1_1_0']} | {r['n']} |" for r in rows),
        "",
    ]
    return "\n".join(lines)
