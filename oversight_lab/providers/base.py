"""Provider-neutral request/response types."""

from __future__ import annotations

from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, Field

from ..schemas import ReviewerView


class ProviderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: str
    model_id: str
    system_prompt: str
    user_prompt: str
    view: ReviewerView
    temperature: float = 0.0
    max_output_tokens: int = 400
    seed: int | None = None
    attempt: int = 1
    context: dict[str, Any] = Field(default_factory=dict)


class ProviderReply(BaseModel):
    model_config = ConfigDict(extra="forbid")

    raw_text: str
    input_tokens: int
    output_tokens: int
    latency_ms: float
    cost_usd: float
    cost_is_estimate: bool = False
    simulated: bool
    provider: str
    model_id: str


class ProviderError(Exception):
    """Raised by a provider when a call fails. ``retryable`` drives the retry policy."""

    def __init__(self, message: str, *, retryable: bool, retry_after_s: float | None = None):
        super().__init__(message)
        self.retryable = retryable
        self.retry_after_s = retry_after_s


class Provider(Protocol):
    name: str
    simulated: bool

    def complete(self, request: ProviderRequest) -> ProviderReply: ...
