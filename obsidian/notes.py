from __future__ import annotations

import re
from datetime import datetime

from .client import ObsidianClient


WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]+)?(?:\|[^\]]+)?\]\]")


class NoteTools:
    def __init__(self, client: ObsidianClient, root: str = "Notes"):
        self.client = client
        self.root = root.strip("/")

    @staticmethod
    def _slug(title: str) -> str:
        return "-".join("".join(ch if ch.isalnum() else " " for ch in title).split()).lower()[:80]

    @staticmethod
    def _wiki(path: str) -> str:
        return f"[[{path.removesuffix('.md')}]]"

    async def create(self, title: str, content: str, related: list[str] | None = None) -> str:
        slug = self._slug(title)
        path = f"{self.root}/{datetime.now().date().isoformat()}-{slug or 'note'}.md"
        related = [r for r in (related or []) if r]
        rel_block = ""
        if related:
            rel_block = "\n## Связанные заметки\n\n" + "\n".join(f"- {self._wiki(r)}" for r in related[:8]) + "\n"
        body = f"---\ntype: note\ncreated: {datetime.now().isoformat()}\n---\n\n# {title.strip()}\n\n{content.strip()}\n{rel_block}"
        await self.client.write(path, body)
        return path

    async def append(self, path: str, content: str, heading: str | None = None) -> None:
        if heading:
            await self.client.append_heading(path, heading, content)
        else:
            await self.client.append(path, content)

    async def add_links(self, path: str, related_paths: list[str]) -> None:
        links = [f"- {self._wiki(p)}" for p in related_paths if p]
        if not links:
            return
        try:
            await self.client.append_heading(path, "Связанные заметки", "\n".join(links))
        except Exception:
            await self.client.append(path, "\n## Связанные заметки\n\n" + "\n".join(links) + "\n")

    @staticmethod
    def extract_links(content: str) -> list[str]:
        return WIKILINK_RE.findall(content)
