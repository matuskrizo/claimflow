"""Token prices used for cost tracking (USD per million tokens, standard API rates).

Source: https://platform.claude.com/docs/en/about-claude/pricing (checked 2026-11-27).
Prices change - update this table when they do. Unknown models are reported with cost 0 and a
warning, never silently mispriced.
"""

from __future__ import annotations

import logging

log = logging.getLogger(__name__)

# model -> (input $/MTok, output $/MTok)
PRICES: dict[str, tuple[float, float]] = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    # Haiku 5.5 is priced by prompt length; claim documents stay far below 100K tokens.
    "claude-haiku-5-5": (0.10, 0.50),
}
HAIKU_LONG_PROMPT = (0.50, 2.50)  # prompts > 100K tokens


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    if model not in PRICES:
        log.warning("No price configured for model %s; reporting cost 0", model)
        return 0.0
    price_in, price_out = PRICES[model]
    if model == "claude-haiku-5-5" and input_tokens > 100_000:
        price_in, price_out = HAIKU_LONG_PROMPT
    return round((input_tokens * price_in + output_tokens * price_out) / 1_000_000, 6)
