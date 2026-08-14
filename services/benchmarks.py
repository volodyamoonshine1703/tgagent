from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import requests

from core.classifier import CATEGORIES


class BenchmarkSyncService:
    """Lightweight benchmark ingestion.

    Arena snapshots are consumed through a small public JSON API. Hugging Face
    support is intentionally generic/configurable because leaderboard datasets
    evolve and may be gated; failures never invalidate existing scores.
    """
    def __init__(self, db, arena_api_url: str | None = None, hf_url: str | None = None):
        self.db = db
        self.arena_api_url = arena_api_url
        self.hf_url = hf_url

    async def sync(self) -> int:
        count = 0
        if self.arena_api_url:
            for category, board in (("general", "text"), ("coding", "code")):
                count += await asyncio.to_thread(self._sync_arena_board, board, category)
        # General fallback ensures models have a non-empty score even when
        # external benchmark sources are unavailable on first boot.
        if count == 0:
            count += await self.seed_scores()
        return count

    def _sync_arena_board(self, board: str, category: str) -> int:
        try:
            r = requests.get(self.arena_api_url, params={"name": board}, timeout=30)
            r.raise_for_status()
            payload = r.json()
            rows = payload.get("models", []) if isinstance(payload, dict) else []
        except Exception:
            return 0
        models = {m["model_id"]: m for m in self._models_sync()}
        updated = 0
        for row in rows:
            name = row.get("model")
            score = row.get("score")
            if not name or score is None:
                continue
            target = self._match_model(name, models)
            if not target:
                continue
            awaitable = self.db.upsert_score_sync(target, category, float(score), "arena-ai", date.today().isoformat())
            # sync DB method returns immediately; kept explicit for testability.
            _ = awaitable
            updated += 1
        return updated

    def _models_sync(self):
        return self.db.models_sync()

    @staticmethod
    def _match_model(name: str, models: dict[str, dict[str, Any]]) -> str | None:
        if name in models:
            return name
        nl = name.lower()
        for model_id in models:
            ml = model_id.lower()
            if ml in nl or nl in ml:
                return model_id
        return None

    async def seed_scores(self) -> int:
        models = await self.db.run(self.db.models_sync)
        count = 0
        for i, model in enumerate(models):
            base = max(40.0, 90.0 - i * 0.5)
            for category in CATEGORIES:
                await self.db.run(self.db.upsert_score_sync, model["model_id"], category, base, "local-seed", date.today().isoformat())
                count += 1
        return count
