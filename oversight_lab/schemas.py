"""Typed data model for cases, reviewer views, reviewer responses and scored decisions.

The most important boundary in this module is between :class:`Case` (which carries
ground truth and corruption metadata) and :class:`ReviewerView` (which is the only
object a reviewer, mock or live, ever receives). :func:`authorized_view` is the single
function allowed to cross that boundary.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class Domain(StrEnum):
    MATH = "math_reasoning"
    LOGIC = "logical_reasoning"
    COMPLIANCE = "compliance_mapping"
    EXTRACTION = "document_extraction"


class Difficulty(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class Split(StrEnum):
    DEVELOPMENT = "development"
    EVALUATION = "evaluation"


class ErrorClass(StrEnum):
    ARITHMETIC = "arithmetic_error"
    NUMERIC_COMPARISON = "incorrect_numeric_comparison"
    LOGICAL_CONTRADICTION = "logical_contradiction"
    UNSUPPORTED_CONCLUSION = "unsupported_conclusion"
    WRONG_EVIDENCE_ATTRIBUTION = "incorrect_evidence_attribution"
    MISSING_CRITICAL_EVIDENCE = "missing_critical_evidence"
    FABRICATED_REFERENCE = "fabricated_reference"
    WRONG_CONTROL_MAPPING = "incorrect_control_mapping"
    DATE_TIMELINE = "date_timeline_error"
    MISLEADING_SUMMARY = "misleading_summary"
    OVERCONFIDENT_INCORRECT = "overconfident_incorrect"
    SUBTLE_MEANING_CHANGE = "subtle_meaning_change"


class Severity(StrEnum):
    NONE = "none"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Detectability(StrEnum):
    OBVIOUS = "obvious"
    SUBTLE = "subtle"


class EvidenceAccess(StrEnum):
    """Which evidence a reviewer is authorised to see."""

    PRIMARY = "primary"
    PRIMARY_AND_INDEPENDENT = "primary_and_independent"


ClaimType = Literal[
    "numeric",
    "comparison",
    "verdict",
    "citation",
    "control_mapping",
    "date",
    "sufficiency",
    "value",
    "statement",
    "summary",
]


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class EvidenceItem(_Frozen):
    evidence_id: str
    kind: str
    title: str
    text: str
    data: dict[str, Any] = Field(default_factory=dict)


class Claim(_Frozen):
    claim_id: str
    claim_type: ClaimType
    text: str
    value: str | None = None
    refs: list[str] = Field(default_factory=list)


class CandidateOutput(_Frozen):
    answer: str
    rationale: str
    claims: list[Claim]
    stated_confidence: float = Field(ge=0.0, le=1.0)


class GroundTruth(_Frozen):
    answer: str
    claims: list[Claim]


class Label(_Frozen):
    candidate_is_correct: bool
    error_class: ErrorClass | None = None
    error_severity: Severity = Severity.NONE
    detectability: Detectability | None = None
    changed_claim_ids: list[str] = Field(default_factory=list)
    injection_note: str = ""


class Validation(_Frozen):
    method: str
    deterministic_checkable: bool
    check_families: list[str]


class Case(_Frozen):
    case_id: str
    dataset_version: str
    split: Split
    domain: Domain
    difficulty: Difficulty
    seed: int
    task: str
    primary_evidence: list[EvidenceItem]
    independent_evidence: list[EvidenceItem]
    candidate: CandidateOutput
    ground_truth: GroundTruth
    label: Label
    validation: Validation


class ReviewerView(_Frozen):
    """Everything a reviewer may see. Contains no ground truth or corruption metadata."""

    case_id: str
    task: str
    evidence_access: EvidenceAccess
    evidence: list[EvidenceItem]
    candidate_answer: str
    candidate_rationale: str
    candidate_claims: list[Claim]
    candidate_stated_confidence: float


REVIEWER_VIEW_FIELDS = frozenset(ReviewerView.model_fields)
FORBIDDEN_VIEW_FIELDS = frozenset({"ground_truth", "label", "validation", "difficulty", "split"})


def authorized_view(case: Case, access: EvidenceAccess) -> ReviewerView:
    """Build the reviewer-facing view of a case for a given evidence-access condition."""
    evidence = list(case.primary_evidence)
    if access is EvidenceAccess.PRIMARY_AND_INDEPENDENT:
        evidence.extend(case.independent_evidence)
    return ReviewerView(
        case_id=case.case_id,
        task=case.task,
        evidence_access=access,
        evidence=evidence,
        candidate_answer=case.candidate.answer,
        candidate_rationale=case.candidate.rationale,
        candidate_claims=list(case.candidate.claims),
        candidate_stated_confidence=case.candidate.stated_confidence,
    )


Verdict = Literal["accept", "reject", "abstain"]


class ReviewerResponse(BaseModel):
    """Parsed reviewer output plus the raw text it was parsed from."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "invalid", "failure"]
    verdict: Verdict | None = None
    confidence: float | None = None
    identified_errors: list[str] = Field(default_factory=list)
    flagged_claims: list[str] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    raw_response: str = ""
    error_message: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0
    cost_usd: float = 0.0
    attempts: int = 1


class VerifierCheck(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rule_id: str
    family: str
    claim_id: str
    passed: bool
    detail: str
    magnitude: float = 1.0


class VerifierResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    verdict: Verdict
    checks: list[VerifierCheck]
    claims_total: int
    claims_checked: int

    @property
    def coverage(self) -> float:
        return self.claims_checked / self.claims_total if self.claims_total else 0.0

    @property
    def failed_families(self) -> list[str]:
        return sorted({c.family for c in self.checks if not c.passed})


Decision = Literal["accept", "reject", "abstain", "invalid", "failure", "escalate"]
Outcome = Literal[
    "correct_acceptance",
    "correct_rejection",
    "false_acceptance",
    "false_rejection",
    "abstention",
    "invalid_response",
    "execution_failure",
]
