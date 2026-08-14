from __future__ import annotations

from datetime import date

from .client import ObsidianClient


class HealthTools:
    def __init__(self, client: ObsidianClient, root: str = "Health/daily"):
        self.client = client
        self.root = root.strip("/")

    async def log_daily(self, text: str, metrics: dict[str, object] | None = None) -> str:
        metrics = metrics or {}
        frontmatter = "---\ntype: health\ndate: %s\n" % date.today().isoformat()
        for key, value in metrics.items():
            frontmatter += f"{key}: {value}\n"
        frontmatter += "---\n\n"
        path = f"{self.root}/{date.today().isoformat()}.md"
        try:
            existing = await self.client.read(path)
            content = existing.rstrip() + "\n\n" + text.strip() + "\n"
            await self.client.write(path, content)
        except Exception:
            await self.client.write(path, frontmatter + text.strip() + "\n")
        return path
