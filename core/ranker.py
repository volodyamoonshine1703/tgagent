from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from core.cost import adjusted_cost, estimate_cost
from core.tokens import estimate_tokens, predict_output_tokens


@dataclass(frozen=True)
class Candidate:
    model_id: str
    input_tokens: int
    predicted_output_tokens: int
    estimated_cost_rub: float
    quality_score: float
    adjusted_cost: float


class ModelRanker:
    def __init__(self, db, output_factor: float):
        self.db = db
        self.output_factor = output_factor

    async def rank(self, messages: list[dict[str,str]], category: str, limit: int = 10) -> list[Candidate]:
        models = await self.db.run(self.db.models_sync)
        result: list[Candidate] = []
        for model in models:
            input_tokens = estimate_tokens(messages, model=model["model_id"])
            predicted_output = predict_output_tokens(input_tokens, self.output_factor)
            quality = await self._quality(model["model_id"], category)
            cost = estimate_cost(input_tokens, predicted_output, float(model["input_price_rub"]), float(model["output_price_rub"]))
            result.append(Candidate(model["model_id"], input_tokens, predicted_output, cost, quality, adjusted_cost(cost, quality)))
        result.sort(key=lambda c: (c.adjusted_cost, c.estimated_cost_rub, -c.quality_score))
        return result[:limit]

    async def _quality(self, model_id: str, category: str) -> float:
        rows = await self.db.run(self.db.scores_sync, model_id)
        relevant = [r for r in rows if r["category"] == category]
        if not relevant:
            return 50.0
        vals = [float(r["score"]) for r in relevant]
        return sum(vals)/len(vals)
