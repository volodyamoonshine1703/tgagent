from __future__ import annotations

from typing import Any


def estimate_tokens(messages: list[dict[str, str]], model: str | None = None) -> int:
    try:
        import toksum  # type: ignore
        # tok sum API has changed across releases, so keep compatibility probes.
        if hasattr(toksum, "count_tokens"):
            return int(toksum.count_tokens(messages, model=model))
        if hasattr(toksum, "TokenCounter"):
            counter = toksum.TokenCounter(model=model) if model else toksum.TokenCounter()
            return int(counter.count(messages))
        if hasattr(toksum, "estimate_tokens"):
            return int(toksum.estimate_tokens(messages, model=model))
    except Exception:
        pass
    text = "\n".join(m.get("content", "") for m in messages)
    return max(1, round(len(text) / 4))


def predict_output_tokens(input_tokens: int, factor: float) -> int:
    return max(1, round(input_tokens * factor))
