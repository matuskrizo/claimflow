from ..config import Settings
from .base import LLMClient, LLMError, LLMResponse
from .heuristic import HeuristicLLM


def build_llm(settings: Settings) -> LLMClient:
    if settings.llm_provider == "heuristic":
        return HeuristicLLM()
    if settings.anthropic_api_key is None:
        raise RuntimeError("CLAIMFLOW_LLM_PROVIDER=anthropic requires ANTHROPIC_API_KEY to be set.")
    from .anthropic_client import AnthropicLLM

    return AnthropicLLM(
        api_key="".join(settings.anthropic_api_key.get_secret_value().split()),  # pasted whitespace
        max_output_tokens=settings.max_output_tokens,
        timeout_seconds=settings.llm_timeout_seconds,
        max_retries=settings.llm_max_retries,
    )


__all__ = ["LLMClient", "LLMError", "LLMResponse", "HeuristicLLM", "build_llm"]
