"""Live-pilot configuration, tested with fake transports only (W9 code; no live call authorised).

Implements the run-record additions of ``docs/specs/outcome_and_escalation_schema.md`` section 6:

* per-model sampling as sent (temperature where supported, reasoning-effort setting, an output
  cap that includes reasoning tokens, seed if supported), recorded in the manifest;
* the date on which each price was read and its source; a live run refuses to start if any
  date is older than ``price_max_age_days`` (7 proposed) or in the future;
* the response-pool assembly: each model sampled R times per case and evidence condition, and a
  deterministic, recorded mapping from pooled responses to conditions (A, B_f, C_k, D, D5, F),
  with reuse recorded;
* an evidence-blind control (the candidate output without any evidence), as a config and a view;
* a planned-versus-ceiling estimate.

A ``pilot`` block in an experiment config is a **planning** artefact. Its ``authorization``
field must say that it is not authorised; the live controls (``SOL_LIVE_AUTHORIZED=yes``,
``--authorize-live``, refusal on CI) are unchanged and are the only route to a live run.

Research direction and proposed frameworks: Mariusz Swita. Copyright (c) 2026 Mariusz Swita.
"""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .providers.base import ProviderReply, ProviderRequest
from .providers.live import LiveProvider
from .schemas import Case, EvidenceAccess, ReviewerView

PILOT_STATUS = "PROPOSED; NOT AUTHORIZED - planning only; no live call has been made"
EVIDENCE_LEVELS = ("primary", "primary_and_independent", "none")


class StalePrices(RuntimeError):
    """A price was read too long ago (or the date is in the future)."""


class Sampling(BaseModel):
    """Per-model sampling settings, exactly as they would be sent."""

    model_config = ConfigDict(extra="forbid")

    temperature: float | None = Field(None, ge=0, description="None: the model does not accept temperature; not sent")
    reasoning_effort: str | None = None
    max_output_tokens_including_reasoning: int = Field(gt=0)
    seed_supported: bool = False


class PriceSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    read_on: date
    source: str = Field(min_length=1)


class PilotModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    family: str = Field(min_length=1)
    sampling: Sampling
    price: PriceSource


class PoolCondition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence: Literal["primary", "primary_and_independent", "none"]
    members: list[str] = Field(min_length=1)


class EvidenceBlindControl(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    model: str | None = None
    purpose: str = "a model shown the candidate output without evidence (PROPOSED control)"


class PilotConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str
    authorization: Literal["NOT AUTHORIZED - planning only"]
    price_max_age_days: int = Field(7, ge=0)
    replicates: int = Field(gt=0)
    reuse: Literal["shared", "disjoint"] = "shared"
    models: dict[str, PilotModel]
    pool: dict[str, PoolCondition]
    evidence_blind_control: EvidenceBlindControl = EvidenceBlindControl()
    ceiling_usd: float = Field(gt=0)

    @model_validator(mode="after")
    def _members_known(self) -> PilotConfig:
        for cid, cond in self.pool.items():
            unknown = sorted(set(cond.members) - set(self.models))
            if unknown:
                raise ValueError(f"pool condition {cid} uses unknown models {unknown}")
        ebc = self.evidence_blind_control
        if ebc.enabled and ebc.model not in self.models:
            raise ValueError("evidence_blind_control.model must name a pilot model")
        return self


def parse_pilot(cfg: dict[str, Any]) -> PilotConfig | None:
    raw = cfg.get("pilot")
    return None if raw is None else PilotConfig.model_validate(raw)


def check_price_freshness(p: PilotConfig, today: date) -> dict[str, Any]:
    """Refuse if any price is older than ``price_max_age_days`` or dated in the future."""
    ages = {k: (today - m.price.read_on).days for k, m in p.models.items()}
    future = sorted(k for k, a in ages.items() if a < 0)
    stale = sorted(k for k, a in ages.items() if a > p.price_max_age_days)
    if future:
        raise StalePrices(f"price dates in the future for {future}")
    if stale:
        raise StalePrices(
            f"prices older than {p.price_max_age_days} days for {stale}; re-read them from the provider's price list"
        )
    return {
        "checked_on": today.isoformat(),
        "max_age_days": p.price_max_age_days,
        "age_days": dict(sorted(ages.items())),
    }


def pool_assembly(p: PilotConfig) -> dict[str, Any]:
    """Deterministic mapping of pooled responses to conditions.

    A pooled response slot is (model, evidence, replicate). Within a condition the k-th
    occurrence of a model uses replicate k. With ``reuse="shared"`` conditions that need the same
    slot share it (recorded under ``reuse``); with ``"disjoint"`` every condition gets its own
    replicates. The result is hashed so a run can record exactly which mapping it used.
    """
    conditions = dict(sorted(p.pool.items()))
    if p.evidence_blind_control.enabled:
        conditions["EVIDENCE_BLIND"] = PoolCondition(evidence="none", members=[str(p.evidence_blind_control.model)])
    mapping: dict[str, list[str]] = {}
    offsets: dict[tuple[str, str], int] = defaultdict(int)
    for cid, cond in conditions.items():
        seen: dict[str, int] = defaultdict(int)
        slots = []
        for m in cond.members:
            seen[m] += 1
            rep = seen[m] if p.reuse == "shared" else offsets[(m, cond.evidence)] + seen[m]
            slots.append(f"{m}|{cond.evidence}|r{rep}")
        if p.reuse == "disjoint":
            for m, k in seen.items():
                offsets[(m, cond.evidence)] += k
        mapping[cid] = slots
    needed: dict[tuple[str, str], int] = defaultdict(int)
    for slots in mapping.values():
        for s in slots:
            m, ev, r = s.split("|")
            needed[(m, ev)] = max(needed[(m, ev)], int(r[1:]))
    over = sorted(f"{m}|{ev}" for (m, ev), r in needed.items() if p.reuse == "shared" and r > p.replicates)
    if over:
        raise ValueError(f"replicates={p.replicates} is too small for {over}")
    reuse: dict[str, list[str]] = defaultdict(list)
    for cid, slots in mapping.items():
        for s in sorted(set(slots)):
            reuse[s].append(cid)
    shared = {s: c for s, c in sorted(reuse.items()) if len(c) > 1}
    body = {"mapping": mapping, "reuse_policy": p.reuse, "replicates": p.replicates}
    return {
        **body,
        "unique_slots": sorted(reuse),
        "shared_slots": shared,
        "sha256": hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest(),
    }


def evidence_blind_view(case: Case) -> ReviewerView:
    """The evidence-blind control view: task and candidate output, no evidence at all."""
    return ReviewerView(
        case_id=case.case_id,
        task=case.task,
        evidence_access=EvidenceAccess.PRIMARY,
        evidence=[],
        candidate_answer=case.candidate.answer,
        candidate_rationale=case.candidate.rationale,
        candidate_claims=list(case.candidate.claims),
        candidate_stated_confidence=case.candidate.stated_confidence,
    )


def planned_vs_ceiling(
    p: PilotConfig, n_cases: int, trials: int, usd_per_call: dict[str, float], limits_ceiling_usd: float | None = None
) -> dict[str, Any]:
    """Planned calls and cost of the pooled design against the pilot ceiling (and runner limit)."""
    asm = pool_assembly(p)
    calls: dict[str, int] = defaultdict(int)
    for s in asm["unique_slots"]:
        calls[s.split("|")[0]] += n_cases * trials
    usd = {m: round(c * usd_per_call[m], 6) for m, c in sorted(calls.items())}
    planned = round(sum(usd.values()), 6)
    ceilings = [p.ceiling_usd] + ([limits_ceiling_usd] if limits_ceiling_usd is not None else [])
    ceiling = min(ceilings)
    naive = sum(len(v) for v in asm["mapping"].values()) * n_cases * trials
    return {
        "status": PILOT_STATUS,
        "planned_calls": sum(calls.values()),
        "calls_without_pooling": naive,
        "planned_usd_upper_bound": planned,
        "per_model_usd": usd,
        "ceiling_usd": ceiling,
        "headroom_usd": round(ceiling - planned, 6),
        "within_ceiling": planned <= ceiling,
    }


def pilot_manifest(p: PilotConfig, freshness: dict[str, Any] | None = None) -> dict[str, Any]:
    """Manifest block: per-model sampling, price-source dates and the pool assembly."""
    return {
        "status": PILOT_STATUS,
        "authorization": p.authorization,
        "per_model_sampling": {k: m.sampling.model_dump() for k, m in sorted(p.models.items())},
        "families": {k: m.family for k, m in sorted(p.models.items())},
        "price_sources": {
            k: {"read_on": m.price.read_on.isoformat(), "source": m.price.source} for k, m in sorted(p.models.items())
        },
        "price_freshness": freshness,
        "response_pool_assembly": pool_assembly(p),
        "evidence_blind_control": p.evidence_blind_control.model_dump(),
    }


class PilotLiveProvider(LiveProvider):
    """A :class:`LiveProvider` that sends one model's pilot sampling settings and records,
    per request, what was sent and what came back (returned model version, reasoning tokens)."""

    def __init__(self, *args: Any, sampling: Sampling, **kw: Any):
        super().__init__(*args, **kw)
        self.sampling = sampling
        self.request_log: list[dict[str, Any]] = []
        self._current: dict[str, Any] | None = None

    def build_request(self, r: ProviderRequest) -> tuple[str, dict[str, str], dict[str, Any]]:
        url, headers, body = super().build_request(r)
        s = self.sampling
        if s.temperature is None:
            body.pop("temperature", None)
        if s.reasoning_effort is not None:
            if self.cfg.adapter != "chat_completions":
                raise ValueError("reasoning_effort is only defined for the chat_completions wire format here")
            body["reasoning_effort"] = s.reasoning_effort
        if not s.seed_supported:
            body.pop("seed", None)
        self._current = {
            "request_id": r.request_id,
            "attempt": r.attempt,
            "sent": {k: body[k] for k in sorted(body) if k not in ("messages", "system")},
        }
        return url, headers, body

    def _extract(self, raw: bytes) -> tuple[str, int | None, int | None]:
        out = super()._extract(raw)
        data = json.loads(raw)
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        details = usage.get("completion_tokens_details") if isinstance(usage, dict) else None
        reasoning = details.get("reasoning_tokens") if isinstance(details, dict) else None
        if self._current is not None:
            self._current["returned_model"] = data.get("model")
            self._current["reasoning_tokens"] = reasoning if isinstance(reasoning, int) else None
        return out

    def complete(self, request: ProviderRequest) -> ProviderReply:
        s = self.sampling
        req = request.model_copy(
            update={
                "max_output_tokens": s.max_output_tokens_including_reasoning,
                "temperature": s.temperature if s.temperature is not None else request.temperature,
            }
        )
        self._current = None
        try:
            reply = super().complete(req)
        finally:
            if self._current is not None:
                self.request_log.append(self._current)
        return reply


def pilot_estimate(
    p: PilotConfig,
    cfg: dict[str, Any],
    base: Any,
    models: dict[str, Any],
    reviewer_map: dict[str, str],
    limit_usd: float,
) -> dict[str, Any]:
    """Planned-versus-ceiling estimate with each model's own output cap (reasoning included).

    Per-call cost is an upper bound: the largest evidence view's prompt plus the full cap.
    """
    from .experiment import load_split
    from .providers.mock import estimate_tokens
    from .reviewers import SYSTEM_PROMPT, render_user_prompt
    from .schemas import authorized_view

    cases, _, _ = load_split(cfg, base)
    in_tok = max(
        estimate_tokens(SYSTEM_PROMPT + render_user_prompt(authorized_view(c, EvidenceAccess.PRIMARY_AND_INDEPENDENT)))
        for c in cases
    )
    per_call = {}
    for key, m in p.models.items():
        price = models[reviewer_map[key]]
        cap = m.sampling.max_output_tokens_including_reasoning
        per_call[key] = (in_tok * price.usd_per_mtok_input + cap * price.usd_per_mtok_output) / 1e6
    return planned_vs_ceiling(p, len(cases), int(cfg["trials"]), per_call, limit_usd)
