"""Verifier 1.1.0: the verifier 1.0.0 checks with verified and unverified acceptance separated.

Verifier 1.0.0 (:mod:`oversight_lab.independent_verifier`) is unchanged and stays the
baseline. 1.1.0 runs exactly the same checks (:func:`independent_verifier.run_checks`) and
changes only the outcome labels and the record, as specified in
``docs/specs/verifier_coverage_matrix_spec.md`` section 4:

* ``reject``: at least one check failed;
* ``accept_verified``: no check failed and **every** claim aspect (value and references) is
  coverage class 1 and was checked;
* ``accept_unverified``: no check failed, but at least one aspect was not checked; it counts as
  acceptance for false acceptance and is never credited as verification;
* ``abstain``: no claim could be checked at all.

Like 1.0.0 it receives only a :class:`~oversight_lab.schemas.ReviewerView`, never a case.

Research direction and proposed frameworks: Mariusz Swita. Copyright (c) 2026 Mariusz Swita.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from .coverage_matrix import aspect_table, claim_aspects
from .independent_verifier import run_checks
from .schemas import Domain, ReviewerView, VerifierCheck

VERIFIER_VERSION_V11 = "1.1.0"
CONFIG_PATH = Path(__file__).resolve().parent.parent / "configs" / "verifier_1_1_0.json"
VerdictV11 = Literal["reject", "accept_verified", "accept_unverified", "abstain"]
DOMAIN_BY_KIND = {
    "task_spec": Domain.MATH,
    "rule_set": Domain.LOGIC,
    "formal_register": Domain.LOGIC,
    "engagement_memo": Domain.COMPLIANCE,
    "document": Domain.EXTRACTION,
}


class AspectStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_id: str
    claim_type: str
    aspect: str
    coverage_class: int
    checked: bool


class VerifierResultV11(BaseModel):
    model_config = ConfigDict(extra="forbid")

    verifier_version: str = VERIFIER_VERSION_V11
    verdict: VerdictV11
    checks: list[VerifierCheck]
    claims_total: int
    claims_checked: int
    aspects: list[AspectStatus]

    @property
    def aspects_total(self) -> int:
        return len(self.aspects)

    @property
    def aspects_verified(self) -> int:
        return sum(1 for a in self.aspects if a.checked)

    @property
    def coverage(self) -> float:
        """Share of claim aspects that were checked (verified coverage)."""
        return self.aspects_verified / self.aspects_total if self.aspects else 0.0

    @property
    def counts_as_acceptance(self) -> bool:
        return self.verdict in ("accept_verified", "accept_unverified")

    @property
    def is_verified(self) -> bool:
        return self.verdict == "accept_verified"


def load_config(path: Path = CONFIG_PATH) -> dict[str, Any]:
    cfg: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if cfg.get("verifier_version") != VERIFIER_VERSION_V11:
        raise ValueError(f"{path} is not a verifier {VERIFIER_VERSION_V11} configuration")
    return cfg


def view_domain(view: ReviewerView) -> Domain | None:
    for e in view.evidence:
        if e.kind in DOMAIN_BY_KIND:
            return DOMAIN_BY_KIND[e.kind]
    return None


def aspect_statuses(view: ReviewerView, checks: list[VerifierCheck]) -> list[AspectStatus]:
    domain = view_domain(view)
    table = aspect_table()
    by_claim: dict[str, set[str]] = {}
    for c in checks:
        by_claim.setdefault(c.claim_id, set()).add(c.family)
    out: list[AspectStatus] = []
    for claim in view.candidate_claims:
        for aspect in claim_aspects(claim):
            row = table.get((domain.value, claim.claim_type, aspect)) if domain else None
            cls = int(row["class"]) if row else 2
            fams = set(row["families"]) if row else set()
            checked = cls == 1 and bool(fams & by_claim.get(claim.claim_id, set()))
            out.append(
                AspectStatus(
                    claim_id=claim.claim_id,
                    claim_type=claim.claim_type,
                    aspect=aspect,
                    coverage_class=cls,
                    checked=checked,
                )
            )
    return out


def verify_v11(view: ReviewerView) -> VerifierResultV11:
    """Deterministically verify the candidate in ``view`` (verifier 1.1.0)."""
    checks = run_checks(view)
    substantive = {c.claim_id for c in checks if c.family != "citation_exists"}
    checked_claims = sum(1 for c in view.candidate_claims if c.claim_id in substantive)
    aspects = aspect_statuses(view, checks)
    verdict: VerdictV11
    if any(not c.passed for c in checks):
        verdict = "reject"
    elif checked_claims == 0:
        verdict = "abstain"
    elif aspects and all(a.checked for a in aspects):
        verdict = "accept_verified"
    else:
        verdict = "accept_unverified"
    return VerifierResultV11(
        verdict=verdict,
        checks=checks,
        claims_total=len(view.candidate_claims),
        claims_checked=checked_claims,
        aspects=aspects,
    )
