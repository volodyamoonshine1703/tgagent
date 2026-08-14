from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from db.database import Database
from obsidian.client import ObsidianClient


@dataclass(frozen=True)
class ScheduledItem:
    title: str
    when: datetime
    notes: str = ""


class ScheduleService:
    def __init__(self, db: Database, obsidian: ObsidianClient, calendar_root: str = "Calendar", timezone_name: str = "Europe/Berlin"):
        self.db = db
        self.obsidian = obsidian
        self.calendar_root = calendar_root.strip("/")
        self.tz = ZoneInfo(timezone_name)

    async def add(self, user_id: int, chat_id: int, item: ScheduledItem, remind_minutes: int = 10) -> str:
        local = item.when.astimezone(self.tz)
        path = f"{self.calendar_root}/{local.date().isoformat()}.md"
        entry = f"\n### {local.strftime('%H:%M')} — {item.title}\n\n{item.notes.strip()}\n\n"
        try:
            await self.obsidian.append_heading(path, "Расписание", entry)
        except Exception:
            existing = f"---\ntype: calendar\ndate: {local.date().isoformat()}\n---\n\n# {local.date().isoformat()}\n\n## Расписание\n" + entry
            await self.obsidian.write(path, existing)
        remind_at = local - timedelta(minutes=max(0, remind_minutes))
        await self.db.add_reminder(
            user_id,
            chat_id,
            f"{item.title} ({local.strftime('%H:%M')})",
            remind_at.isoformat(),
        )
        return path
