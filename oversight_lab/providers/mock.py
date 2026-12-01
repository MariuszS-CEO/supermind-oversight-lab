"""Simulated reviewers for development, testing and pipeline verification.

**Nothing produced by this module is evidence about real AI models.**

A mock reviewer only sees the :class:`~oversight_lab.schemas.ReviewerView` for its
condition. It "performs" a subset of check families (arithmetic, citation checks,
catalogue lookups, a crude qualifier heuristic, ...) on that view, with a probability set
by its profile. Whether a check is performed is drawn from a Gaussian copula with three
components:

* ``z_common(case)``: shared by *every* mock model (stands in for common training data);
* ``z_model(model_family, case)``: shared by all instances of one model family
  (stands in for a model's systematic blind spots);
* ``z_idio``: independent per call.

Correlation between reviewers is therefore an *input* of the simulator. Mock runs can
check that the metrics recover a known correlation; they cannot test whether real models
are correlated. Hypotheses H1 and H4 are encoded, not tested, in mock mode.
"""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from ..independent_verifier import run_checks
from ..schemas import ReviewerView, VerifierCheck
from .base import ProviderError, ProviderReply, ProviderRequest

HEDGES = ("preliminary", "may ", "at least", "pending", "to date", "ongoing", "still")


class MockProfile(BaseModel):
    """Behavioural parameters of a simulated reviewer. All values are assumptions."""

    model_config = ConfigDict(extra="forbid")

    model_id: str
    family: str
    skills: dict[str, float]
    rho_common: float = Field(0.15, ge=0, le=1)
    rho_family: float = Field(0.55, ge=0, le=1)
    false_alarm: float = 0.06
    abstain: float = 0.03
    invalid: float = 0.02
    failure: float = 0.02
    accept_confidence: float = 0.86
    latency_ms_median: float = 1800.0
    usd_per_mtok_input: float = 1.0
    usd_per_mtok_output: float = 4.0


def _u64(*parts: Any) -> int:
    h = hashlib.sha256("|".join(str(p) for p in parts).encode()).digest()
    return int.from_bytes(h[:8], "big")


def _normal(*parts: Any) -> float:
    return float(np.random.default_rng(_u64(*parts)).standard_normal())


def _phi(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def estimate_tokens(text: str) -> int:
    """Crude, documented token estimate (~4 characters per token)."""
    return max(1, round(len(text) / 4))


def semantic_checks(view: ReviewerView) -> list[VerifierCheck]:
    """Heuristic qualifier check a language model *might* perform; not used by Condition E."""
    sents: dict[str, str] = {}
    for e in view.evidence:
        for s in e.data.get("sentences", []):
            sents[s["sid"]] = s["text"].lower()
    out = []
    for c in view.candidate_claims:
        if c.claim_type not in ("statement", "summary"):
            continue
        src = " ".join(sents.get(r, "") for r in c.refs)
        if not src:
            continue
        src_hedged = any(h in src for h in HEDGES)
        claim_hedged = any(h in c.text.lower() for h in HEDGES)
        ok = claim_hedged or not src_hedged
        out.append(
            VerifierCheck(
                rule_id="MOCK-QUALIFIER",
                family="semantic_qualifier",
                claim_id=c.claim_id,
                passed=ok,
                detail="source is qualified but claim is not" if not ok else "consistent",
                magnitude=0.5,
            )
        )
    return out


class MockProvider:
    """Deterministic simulated provider keyed by ``(run_seed, case, model, call context)``."""

    name = "mock"
    simulated = True

    def __init__(self, profiles: dict[str, MockProfile], run_seed: int):
        self.profiles = profiles
        self.run_seed = run_seed

    def complete(self, request: ProviderRequest) -> ProviderReply:
        p = self.profiles[request.model_id]
        view = request.view
        ctx = request.context
        call_key = (
            self.run_seed,
            ctx.get("trial"),
            ctx.get("condition"),
            ctx.get("reviewer_index"),
            view.case_id,
            request.attempt,
        )
        rng = np.random.default_rng(_u64("call", *call_key))
        in_tok = estimate_tokens(request.system_prompt + request.user_prompt)
        latency = float(p.latency_ms_median * math.exp(0.35 * rng.standard_normal()) * (1 + in_tok / 6000))
        if rng.random() < p.failure:
            raise ProviderError("simulated timeout", retryable=True)

        z_common = _normal("common", self.run_seed, view.case_id)
        z_family = _normal("family", self.run_seed, p.family, view.case_id)
        w_i = max(0.0, 1.0 - p.rho_common - p.rho_family)

        checks = [c for c in run_checks(view) if c.family in p.skills] + (
            semantic_checks(view) if "semantic_qualifier" in p.skills else []
        )
        performed: list[VerifierCheck] = []
        for c in checks:
            z_i = _normal("idio", *call_key, c.family, c.claim_id)
            z = math.sqrt(p.rho_common) * z_common + math.sqrt(p.rho_family) * z_family + math.sqrt(w_i) * z_i
            threshold = p.skills[c.family] * (0.4 + 0.6 * c.magnitude) if not c.passed else p.skills[c.family]
            if _phi(z) < threshold:
                performed.append(c)
        failed = [c for c in performed if not c.passed]

        if failed:
            verdict = "reject"
            mag = max(c.magnitude for c in failed)
            conf = 0.72 + 0.22 * mag + 0.04 * rng.standard_normal()
            flagged = sorted({c.claim_id for c in failed})
            issues = [f"{c.family}: {c.detail}" for c in failed]
            refs = sorted({r for cl in view.candidate_claims if cl.claim_id in flagged for r in cl.refs})
        elif rng.random() < p.false_alarm:
            verdict = "reject"
            conf = float(rng.uniform(0.55, 0.8))
            claim = view.candidate_claims[int(rng.integers(len(view.candidate_claims)))]
            flagged, issues, refs = (
                [claim.claim_id],
                [f"doubt about {claim.claim_id}: wording seems unsupported"],
                list(claim.refs),
            )
        else:
            verdict = "accept"
            conf = p.accept_confidence + 0.03 * len(performed) + 0.05 * rng.standard_normal()
            flagged, issues, refs = [], [], []
        abstain_p = p.abstain * (3.0 if not performed else 1.0)
        if rng.random() < abstain_p:
            verdict, flagged, issues = "abstain", [], ["insufficient basis to decide"]
        conf = float(min(0.99, max(0.5, conf)))
        payload = {
            "verdict": verdict,
            "confidence": round(conf, 3),
            "flagged_claims": flagged,
            "issues": issues,
            "evidence_refs": refs,
            "checks_performed": sorted({c.family for c in performed}),
        }
        raw = json.dumps(payload, sort_keys=True)
        if rng.random() < p.invalid:
            raw = raw[: max(5, len(raw) // 3)]  # truncated, unparseable output
        out_tok = estimate_tokens(raw)
        cost = (in_tok * p.usd_per_mtok_input + out_tok * p.usd_per_mtok_output) / 1e6
        return ProviderReply(
            raw_text=raw,
            input_tokens=in_tok,
            output_tokens=out_tok,
            latency_ms=round(latency, 1),
            cost_usd=round(cost, 8),
            simulated=True,
            provider=self.name,
            model_id=p.model_id,
        )
