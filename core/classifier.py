from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from aitunnel.client import AiTunnelClient, AiTunnelError

CATEGORIES = ("coding", "creative", "reasoning", "math", "general")


@dataclass(frozen=True)
class Classification:
    category: str
    confidence: float
    source: str


class PromptClassifier:
    def __init__(self, client: AiTunnelClient, preferred_model: str | None, confidence_threshold: float):
        self.client = client
        self.preferred_model = preferred_model
        self.confidence_threshold = confidence_threshold

    async def classify(self, prompt: str, cheap_model: str | None = None) -> Classification:
        local = self._heuristic(prompt)
        if local.confidence >= 0.90:
            return local
        model = self.preferred_model or cheap_model
        if not model:
            return local
        messages = [
            {"role":"system","content":"Classify the user prompt into exactly one of coding, creative, reasoning, math, general. Return only JSON: {\"category\":\"...\",\"confidence\":0.0}"},
            {"role":"user","content":prompt[:12000]},
        ]
        try:
            res = await self.client.chat(model, messages, {"temperature":0,"max_tokens":50}, stream=False)
            obj = json.loads(res.text.strip().strip("`").replace("json", "", 1).strip())
            category = obj.get("category")
            confidence = float(obj.get("confidence", 0))
            if category in CATEGORIES and confidence >= self.confidence_threshold:
                return Classification(category, min(1, max(0, confidence)), "llm")
        except (AiTunnelError, ValueError, json.JSONDecodeError, AttributeError):
            pass
        return local

    def _heuristic(self, prompt: str) -> Classification:
        p = prompt.lower()
        patterns: dict[str, list[str]] = {
            "coding": ["python", "javascript", "typescript", "sql", "код", "программа", "функц", "api", "bug", "debug", "class ", "import ", "```"],
            "math": ["реши", "уравнен", "integral", "интеграл", "производн", "вероятн", "математ", "calculate", "formula", "∑", "√"],
            "reasoning": ["почему", "докажи", "сравни", "проанализируй", "логик", "reason", "trade-off", "стратег"],
            "creative": ["напиши рассказ", "стих", "слоган", "story", "poem", "creative", "придумай", "сценари"],
        }
        scores = {k: sum(1 for x in words if x in p) for k, words in patterns.items()}
        if "```" in p:
            scores["coding"] += 3
        category = max(scores, key=scores.get)
        score = scores[category]
        if score == 0:
            return Classification("general", 0.50, "heuristic")
        sorted_scores = sorted(scores.values(), reverse=True)
        margin = score - (sorted_scores[1] if len(sorted_scores) > 1 else 0)
        confidence = min(0.94, 0.62 + 0.10*min(score,3) + 0.08*min(margin,2))
        return Classification(category, confidence, "heuristic")
