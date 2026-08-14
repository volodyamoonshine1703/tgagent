from __future__ import annotations

import asyncio
import re
from typing import Any

import requests
from bs4 import BeautifulSoup


class PriceSyncService:
    def __init__(self, client, db, prices_url: str):
        self.client = client
        self.db = db
        self.prices_url = prices_url

    async def sync(self) -> int:
        models = await self._from_api()
        if not models:
            models = await asyncio.to_thread(self._from_html)
        if models:
            return await self.db.run(self.db.replace_models_sync, models)
        return 0

    async def sync_html_only(self) -> int:
        models = await asyncio.to_thread(self._from_html)
        if models:
            return await self.db.run(self.db.replace_models_sync, models)
        return 0

    async def sync_for_user(self, client) -> int:
        try:
            data = await client.models()
        except Exception:
            return 0
        normalized = [self._normalize(m) for m in data]
        normalized = [m for m in normalized if m and m["model_id"]]
        if normalized:
            return await self.db.run(self.db.replace_models_sync, normalized)
        return 0

    async def _from_api(self) -> list[dict[str, Any]]:
        try:
            data = await self.client.models()
        except Exception:
            return []
        normalized = [self._normalize(m) for m in data]
        return [m for m in normalized if m and m["model_id"]]

    def _from_html(self) -> list[dict[str, Any]]:
        try:
            r = requests.get(self.prices_url, timeout=30)
            r.raise_for_status()
            soup = BeautifulSoup(r.text, "html.parser")
        except Exception:
            return []
        rows: list[dict[str, Any]] = []
        # Preserve only model identifiers here. API-backed user sync should fill prices.
        text = soup.get_text(" ", strip=True)
        ids = sorted(set(re.findall(
            r"[A-Za-z0-9_.:/-]+(?:7b|8b|13b|14b|32b|70b|72b|mini|large|pro|flash|haiku|sonnet|opus)[A-Za-z0-9_.:/-]*",
            text,
            flags=re.I,
        )))
        for model_id in ids:
            rows.append({"model_id": model_id, "input_price_rub": 0.0, "output_price_rub": 0.0, "raw": {"source": "html-fallback"}})
        return rows

    def _normalize(self, raw: dict[str, Any]) -> dict[str, Any] | None:
        if not isinstance(raw, dict):
            return None
        model_id = raw.get("id") or raw.get("model") or raw.get("name")
        if not model_id:
            return None
        pricing = raw.get("pricing") or raw.get("price") or {}
        if isinstance(pricing, str):
            pricing = {}

        def num(*vals):
            for value in vals:
                try:
                    return float(value)
                except (TypeError, ValueError):
                    pass
            return 0.0

        return {
            "model_id": model_id,
            "provider": raw.get("owned_by") or raw.get("provider"),
            "input_price_rub": num(raw.get("input_price_rub"), pricing.get("input_price_rub"), pricing.get("prompt"), pricing.get("input")),
            "output_price_rub": num(raw.get("output_price_rub"), pricing.get("output_price_rub"), pricing.get("completion"), pricing.get("output")),
            "context_length": raw.get("context_length") or raw.get("context_window"),
            "supports_stream": raw.get("supports_stream", True),
            "enabled": True,
            "raw": raw,
        }
