from __future__ import annotations


def estimate_cost(input_tokens: int, output_tokens: int, input_price_rub: float, output_price_rub: float) -> float:
    return (input_tokens / 1_000_000) * input_price_rub + (output_tokens / 1_000_000) * output_price_rub


def adjusted_cost(cost_rub: float, quality_score: float) -> float:
    return cost_rub / max(quality_score, 1.0)
