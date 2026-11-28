"""Claude via the Anthropic API, using structured outputs.

`messages.parse(output_format=<PydanticModel>)` constrains the model to return JSON that matches
the schema, and the SDK validates it into the Pydantic object. We therefore never regex-parse model
text. Retries with exponential backoff on rate limits / 5xx are handled by the SDK (max_retries).
"""

from __future__ import annotations

import time

import anthropic
import pydantic

from .base import LLMError, LLMResponse, T
from .pricing import cost_usd


class AnthropicLLM:
    provider = "anthropic"

    def __init__(
        self,
        api_key: str,
        max_output_tokens: int = 16000,
        timeout_seconds: float = 60.0,
        max_retries: int = 2,
        client: anthropic.Anthropic | None = None,
    ) -> None:
        self._client = client or anthropic.Anthropic(
            api_key=api_key, timeout=timeout_seconds, max_retries=max_retries
        )
        self._max_tokens = max_output_tokens

    def structured(self, *, system: str, user: str, schema: type[T], model: str) -> LLMResponse[T]:
        started = time.perf_counter()
        try:
            message = self._client.messages.parse(
                model=model,
                max_tokens=self._max_tokens,
                system=system,
                messages=[{"role": "user", "content": user}],
                output_format=schema,
            )
        except anthropic.APIError as exc:
            raise LLMError(f"Chyba Anthropic API: {exc}") from exc
        except pydantic.ValidationError as exc:
            # The SDK parses the JSON before we can look at stop_reason: a cut-off answer (thinking
            # used up max_tokens) arrives here as a validation error, not as stop_reason.
            raise LLMError(
                "Model vrátil neplatný alebo orezaný JSON (pravdepodobne minul max_tokens)."
            ) from exc
        latency_ms = (time.perf_counter() - started) * 1000

        if message.stop_reason == "max_tokens":
            raise LLMError("Výstup modelu bol orezaný (max_tokens), zvýšte max_output_tokens.")
        if message.stop_reason == "refusal":
            raise LLMError("Model odmietol spracovať dokument.")

        output = message.parsed_output
        if output is None:
            raise LLMError("Model nevrátil štruktúrovaný výstup.")

        usage = message.usage
        return LLMResponse(
            output=output,
            model=model,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            latency_ms=latency_ms,
            cost_usd=cost_usd(model, usage.input_tokens, usage.output_tokens),
        )
