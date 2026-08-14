from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .client import ObsidianClient
from .notes import NoteTools


@dataclass
class GraphTools:
    client: ObsidianClient
    notes: NoteTools

    async def suggest_related(self, query: str, limit: int = 5) -> list[str]:
        result = await self.client.search_simple(query)
        paths: list[str] = []

        def walk(obj: Any):
            if isinstance(obj, dict):
                for k, v in obj.items():
                    if k.lower() in {"path", "file", "filename"} and isinstance(v, str) and v.endswith(".md"):
                        paths.append(v)
                    else:
                        walk(v)
            elif isinstance(obj, list):
                for item in obj:
                    walk(item)

        walk(result)
        seen: set[str] = set()
        out: list[str] = []
        for p in paths:
            if p not in seen:
                seen.add(p)
                out.append(p)
            if len(out) >= limit:
                break
        return out

    async def connect(self, source_path: str, target_paths: list[str]) -> None:
        await self.notes.add_links(source_path, target_paths)
