from __future__ import annotations

from typing import Any

from core.classifier import PromptClassifier
from core.ranker import ModelRanker


class ChatService:
    def __init__(self, db, client, classifier, ranker):
        self.db = db
        self.client = client
        self.classifier: PromptClassifier = classifier
        self.ranker: ModelRanker = ranker

    async def prepare(self, telegram_user_id: int, telegram_chat_id: int, prompt: str) -> dict[str, Any]:
        user_id = await self.db.run(self.db.upsert_user_sync, telegram_user_id)
        chat_id = await self.db.run(self.db.get_or_create_chat_sync, user_id, telegram_chat_id)
        settings = await self.db.run(self.db.get_settings_sync, user_id)
        history = await self.db.run(self.db.recent_messages_sync, chat_id, None)
        preset = await self.db.run(self.db.active_preset_sync, chat_id)
        messages = []
        if preset and preset.get("system_prompt"):
            messages.append({"role":"system","content":preset["system_prompt"]})
        messages.extend({"role":m["role"],"content":m["content"]} for m in history)
        messages.append({"role":"user","content":prompt})
        return {"user_id":user_id,"chat_id":chat_id,"settings":settings,"messages":messages,"preset":preset}

    async def classify_and_rank(self, prompt: str, messages: list[dict[str,str]]) -> dict[str, Any]:
        models = await self.db.run(self.db.models_sync)
        cheap = models[0]["model_id"] if models else None
        classification = await self.classifier.classify(prompt, cheap)
        ranked = await self.ranker.rank(messages, classification.category, 10)
        return {"classification":classification,"ranked":ranked}
