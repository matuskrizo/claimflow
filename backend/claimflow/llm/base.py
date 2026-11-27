"""Provider-independent interface for structured LLM calls.

The pipeline depends only on `LLMClient`. Swapping Claude for another provider, or for the
offline heuristic baseline, means writing one class - no pipeline changes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass
class LLMResponse(Generic[T]):
    output: T
    model: str
    input_tokens: int
    output_tokens: int
    latency_ms: float
    cost_usd: float


class LLMError(RuntimeError):
    """Raised when the model cannot produce a valid structured answer."""


class LLMClient(Protocol):
    provider: str

    def structured(
        self,
        *,
        system: str,
        user: str,
        schema: type[T],
        model: str,
    ) -> LLMResponse[T]: ...
