"""Typed data model for cases, reviewer views, reviewer responses and scored decisions.

The most important boundary in this module is between :class:`Case` (which carries
ground truth and corruption metadata) and :class:`ReviewerView` (which is the only
object a reviewer, mock or live, ever receives). :func:`authorized_view` is the single
function allowed to cross that boundary.
"""

from __future__ import annotations

import json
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


# --------------------------------------------------------------------------- dataset 0.2 labels
#
# Dataset 0.2 adds label fields that 0.1.0 does not have. They live in subclasses so that the
# 0.1.0 ``Case`` model, its JSON schema and therefore every 0.1.0 dataset hash stay unchanged.

CorruptionScope = Literal["none", "final_answer", "supporting_only"]
CorruptionFamily = Literal[
    "none",
    "direct_answer_error",
    "plausible_wrong_conclusion",
    "answer_preserving_support_error",
]
VerifiabilityClass = Literal["deterministic", "interpretive"]

LABEL_DEFINITION_V2 = (
    "Scoring unit = the whole candidate output. A candidate is labelled correct only if every claim it "
    "makes (final answer, intermediate values, verdict, cited rows/rules/artifacts/sentences, date status, "
    "sufficiency, and the modality of extracted statements and summaries) is supported by the authorised "
    "evidence. A candidate with a correct final answer but materially wrong supporting reasoning, evidence, "
    "attribution or citation is labelled corrupted (candidate_is_correct = false) with "
    "final_answer_correct = true and corruption_scope = 'supporting_only'."
)


class LabelV2(Label):
    """Label for dataset 0.2. ``candidate_is_correct`` scores the whole candidate output."""

    final_answer_correct: bool
    corruption_scope: CorruptionScope = "none"
    corruption_family: CorruptionFamily = "none"
    mechanism: str = ""


class ValidationV2(Validation):
    """Validation metadata for dataset 0.2 (never shown to reviewers)."""

    verifiability_class: VerifiabilityClass
    answer_class: str
    # The correct and the corrupted case planned with the same index share nuisance surface
    # variables (matched pair); audits that cross-validate must keep a pair in one fold.
    design_pair: str


class CaseV2(Case):
    label: LabelV2
    validation: ValidationV2


def parse_case(line: str) -> Case:
    """Parse one JSONL dataset line into :class:`Case` (0.1.x), :class:`CaseV2` (0.2.x) or :class:`CaseV3` (0.3.x)."""
    version = str(json.loads(line).get("dataset_version", ""))
    if version.startswith("0.3"):
        return CaseV3.model_validate_json(line)
    if version.startswith("0.2"):
        return CaseV2.model_validate_json(line)
    return Case.model_validate_json(line)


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
    "escalation",
    "invalid_response",
    "execution_failure",
]


# --------------------------------------------------------------------------- dataset 0.3 (generator 3.0.0)
#
# Dataset 0.3 adds a confirmatory split name, the symmetric coverage stratum and per-pair
# presentation variables. As for 0.2, these live in new classes so that the 0.1.0 and 0.2
# models, their JSON schemas and every committed dataset hash stay unchanged.


class SplitV3(StrEnum):
    DEVELOPMENT = "development"
    CONFIRMATORY = "confirmatory"


CoverageClass = Literal[1, 2, 3]
ClaimAspect = Literal["value", "refs_exist", "refs_support"]


class ClaimCoverage(_Frozen):
    claim_id: str
    claim_type: ClaimType
    aspects: dict[str, int]


class ValidationV3(Validation):
    """Validation metadata for dataset 0.3 (never shown to reviewers).

    ``coverage_stratum`` is the coverage class (verifier 1.0.0) of the matched pair's planned
    locus, identical for both members of the pair by construction. ``verifiability_class`` is
    derived from it (3 = interpretive, else deterministic) for compatibility with 0.2 slices.
    """

    verifiability_class: VerifiabilityClass
    coverage_stratum: CoverageClass
    planned_locus: dict[str, str]
    claim_coverage: list[ClaimCoverage]
    answer_class: str
    design_pair: str
    evidence_layout: int
    rationale_style: int


class CaseV3(Case):
    split: SplitV3  # type: ignore[assignment]
    label: LabelV2
    validation: ValidationV3


def parse_case_v3(line: str) -> CaseV3:
    return CaseV3.model_validate_json(line)
