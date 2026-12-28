"""Prices per 1M tokens, used for the spend guard and costs.csv.

Recorded 2026-12-28. Claude prices from the Claude API model table; OpenAI
prices from the gpt-6.3-astra model page and the prompt caching guide. The
Claude cache-read rate is set to 10% of input (an upper estimate) so the spend
guard errs high.
"""

PRICES = {
    "claude-opus-5-6": {"input": 4.00, "cache_write": 5.00, "cache_read": 0.40, "output": 20.00},
    "claude-fable-5-2": {"input": 8.00, "cache_write": 10.00, "cache_read": 0.80, "output": 40.00},
    "claude-sonnet-5-6": {"input": 2.00, "cache_write": 2.50, "cache_read": 0.20, "output": 10.00},
    "gpt-6.2-sol": {"input": 2.00, "cache_write": 2.50, "cache_read": 0.10, "output": 10.00},
    "gpt-6.3-astra": {"input": 8.00, "cache_write": 10.00, "cache_read": 0.40, "output": 40.00},
    # used only by tests
    "fake": {"input": 0.0, "cache_write": 0.0, "cache_read": 0.0, "output": 0.0},
}


def cost(model: str, u: dict) -> float:
    p = PRICES[model]
    return (u["input_uncached"] * p["input"] + u["cache_write"] * p["cache_write"]
            + u["cache_read"] * p["cache_read"] + u["output"] * p["output"]) / 1e6
