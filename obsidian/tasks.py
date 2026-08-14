from __future__ import annotations

from datetime import date, datetime

from .client import ObsidianClient


class TaskTools:
    def __init__(self, client: ObsidianClient, root: str = "Tasks"):
        self.client = client
        self.root = root.strip("/")

    async def create(self, title: str, due: str | None = None, priority: str = "normal", project: str | None = None, schedule_at: str | None = None) -> str:
        safe = " ".join(title.split()).strip()
        if not safe:
            raise ValueError("Пустое название задачи")
        path = f"{self.root}/{date.today().isoformat()}-{safe[:60].replace('/', '-')}.md"
        content = (
            "---\n"
            "type: task\n"
            "status: active\n"
            f"priority: {priority}\n"
            f"due: {due or ''}\n"
            f"schedule_at: {schedule_at or ''}\n"
            f"project: {project or ''}\n"
            "---\n\n"
            f"- [ ] {safe}\n"
        )
        await self.client.write(path, content)
        return path

    async def complete(self, path: str) -> None:
        content = await self.client.read(path)
        content = content.replace("status: active", "status: done", 1).replace("- [ ] ", "- [x] ", 1)
        await self.client.write(path, content)

    async def search_open(self, query: str = "") -> str:
        q = query.strip()
        result = await self.client.search_simple(q or "type: task status: active")
        return str(result)[:12000]
