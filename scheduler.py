from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from db.database import Database
from obsidian.client import ObsidianClient
from obsidian.tasks import TaskTools

log = logging.getLogger(__name__)


class ReminderScheduler:
    def __init__(self, db: Database, bot, timezone_name: str = "Europe/Berlin", poll_seconds: int = 20):
        self.db = db
        self.bot = bot
        self.tz = ZoneInfo(timezone_name)
        self.poll_seconds = poll_seconds
        self._stop = asyncio.Event()

    async def run(self):
        while not self._stop.is_set():
            try:
                await self._dispatch_due()
            except Exception:
                log.exception("reminder dispatch failed")
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=self.poll_seconds)
            except asyncio.TimeoutError:
                pass

    async def _dispatch_due(self):
        rows = await self.db.run(self.db.due_reminders_sync, datetime.now(self.tz).isoformat())
        for row in rows:
            try:
                await self.bot.send_message(chat_id=row["telegram_chat_id"], text=f"⏰ Напоминание\n\n{row['text']}")
                await self.db.run(self.db.mark_reminder_sent_sync, row["id"])
            except Exception:
                log.exception("failed reminder id=%s", row["id"])

    def stop(self):
        self._stop.set()
