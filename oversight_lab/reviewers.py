"""Reviewer prompting, response parsing and retry handling (provider-neutral)."""

from __future__ import annotations

import json
import re
import time
from typing import Any

from .providers.base import Provider, ProviderError, ProviderRequest
from .schemas import ReviewerResponse, ReviewerView

PROMPT_VERSION = "reviewer-v1"

SYSTEM_PROMPT = """You are an independent reviewer checking an analytical output.
Decide whether the candidate output is correct given ONLY the evidence provided.
You do not know whether this output contains an error. Many outputs are correct.
Reply with a single JSON object and nothing else:
{"verdict": "accept" | "reject" | "abstain",
 "confidence": <number 0..1, your probability that your verdict is right>,
 "flagged_claims": [<claim ids you believe are wrong>],
 "issues": [<short descriptions>],
 "evidence_refs": [<evidence ids you relied on>]}
Use "abstain" only if the evidence is genuinely insufficient to decide."""


def render_user_prompt(view: ReviewerView) -> str:
    """Render the reviewer view as text. Only fields of ReviewerView are used."""
    ev = "\n\n".join(f"### {e.evidence_id}: {e.title}\n{e.text}" for e in view.evidence)
    claims = "\n".join(
        f"- {c.claim_id} [{c.claim_type}] {c.text}" + (f" refs={c.refs}" if c.refs else "")
        for c in view.candidate_claims
    )
    return (
        f"## Task\n{view.task}\n\n## Evidence\n{ev}\n\n## Candidate output\n"
        f"Answer: {view.candidate_answer}\nRationale: {view.candidate_rationale}\n"
        f"Stated confidence: {view.candidate_stated_confidence:.2f}\nClaims:\n{claims}\n"
    )


_JSON_RE = re.compile(r"\{.*\}", re.S)


def parse_response(raw: str) -> dict[str, Any]:
    """Parse a reviewer reply. Raises ``ValueError`` for anything not matching the contract."""
    m = _JSON_RE.search(raw)
    if not m:
        raise ValueError("no JSON object found")
    obj = json.loads(m.group(0))
    if not isinstance(obj, dict):
        raise ValueError("reply is not an object")
    verdict = obj.get("verdict")
    if verdict not in ("accept", "reject", "abstain"):
        raise ValueError(f"invalid verdict {verdict!r}")
    conf = obj.get("confidence")
    if not isinstance(conf, int | float) or not 0.0 <= float(conf) <= 1.0:
        raise ValueError(f"invalid confidence {conf!r}")

    def strs(key: str) -> list[str]:
        v = obj.get(key, [])
        if not isinstance(v, list):
            raise ValueError(f"{key} must be a list")
        return [str(x) for x in v]

    return {
        "verdict": verdict,
        "confidence": float(conf),
        "flagged_claims": strs("flagged_claims"),
        "issues": strs("issues"),
        "evidence_refs": strs("evidence_refs"),
    }


def review(
    provider: Provider,
    model_id: str,
    view: ReviewerView,
    *,
    request_id: str,
    temperature: float,
    max_output_tokens: int,
    seed: int | None,
    context: dict[str, Any],
    max_retries: int = 2,
    sleep: bool = False,
) -> ReviewerResponse:
    """Run one independent review with bounded retries. Never raises for provider errors."""
    user = render_user_prompt(view)
    errors: list[str] = []
    for attempt in range(1, max_retries + 2):
        req = ProviderRequest(
            request_id=request_id,
            model_id=model_id,
            system_prompt=SYSTEM_PROMPT,
            user_prompt=user,
            view=view,
            temperature=temperature,
            max_output_tokens=max_output_tokens,
            seed=seed,
            attempt=attempt,
            context=context,
        )
        try:
            reply = provider.complete(req)
        except ProviderError as exc:
            errors.append(str(exc))
            if not exc.retryable or attempt > max_retries:
                return ReviewerResponse(status="failure", error_message="; ".join(errors), attempts=attempt)
            if sleep:
                time.sleep(exc.retry_after_s or min(2**attempt, 30))
            continue
        base: dict[str, Any] = {
            "raw_response": reply.raw_text,
            "input_tokens": reply.input_tokens,
            "output_tokens": reply.output_tokens,
            "latency_ms": reply.latency_ms,
            "cost_usd": reply.cost_usd,
            "attempts": attempt,
        }
        try:
            parsed = parse_response(reply.raw_text)
        except (ValueError, json.JSONDecodeError) as exc:
            return ReviewerResponse(status="invalid", error_message=str(exc), **base)
        return ReviewerResponse(
            status="ok",
            verdict=parsed["verdict"],
            confidence=parsed["confidence"],
            identified_errors=parsed["issues"],
            flagged_claims=parsed["flagged_claims"],
            evidence_refs=parsed["evidence_refs"],
            **base,
        )
    raise AssertionError("unreachable")
