from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from obsidian.health import HealthTools
from obsidian.notes import NoteTools
from obsidian.tasks import TaskTools
from obsidian.client import ObsidianClient
from obsidian.graph import GraphTools


@dataclass
class PersonalTools:
    obsidian: ObsidianClient
    tasks: TaskTools
    notes: NoteTools
    health: HealthTools
    graph: GraphTools

    @classmethod
    def build(cls, obsidian: ObsidianClient, cfg: Any) -> "PersonalTools":
        notes = NoteTools(obsidian, cfg.obsidian_notes_root)
        return cls(
            obsidian=obsidian,
            tasks=TaskTools(obsidian, cfg.obsidian_tasks_root),
            notes=notes,
            health=HealthTools(obsidian, cfg.obsidian_health_root),
            graph=GraphTools(obsidian, notes),
        )

    async def relevant_context(self, query: str, limit_chars: int = 8000) -> str:
        try:
            result = await self.obsidian.search_simple(query)
            return str(result)[:limit_chars]
        except Exception:
            return ""

    async def execute(self, name: str, args: dict[str, Any]) -> str:
        if name == "create_task":
            return await self.tasks.create(
                str(args["title"]),
                due=args.get("due"),
                priority=args.get("priority", "normal"),
                project=args.get("project"),
                schedule_at=args.get("schedule_at"),
            )
        if name == "create_note":
            related = await self.graph.suggest_related(str(args.get("content", args["title"])), 5)
            return await self.notes.create(str(args["title"]), str(args.get("content", "")), related=related)
        if name == "append_note":
            await self.notes.append(str(args["path"]), str(args["content"]), args.get("heading"))
            return str(args["path"])
        if name == "log_health":
            return await self.health.log_daily(str(args["text"]))
        if name == "search_vault":
            result = await self.obsidian.search_simple(str(args["query"]))
            return str(result)[:12000]
        if name == "related_notes":
            result = await self.graph.suggest_related(str(args["query"]), int(args.get("limit", 5)))
            return "\n".join(result) or "Ничего не найдено."
        raise ValueError(f"Unknown tool: {name}")

    def definitions(self) -> list[dict[str, Any]]:
        return [
            {"type":"function","function":{"name":"create_task","description":"Создать личную задачу в Obsidian.","parameters":{"type":"object","properties":{"title":{"type":"string"},"due":{"type":"string"},"priority":{"type":"string"},"project":{"type":"string"},"schedule_at":{"type":"string"}},"required":["title"]}}},
            {"type":"function","function":{"name":"create_note","description":"Создать личную заметку в Obsidian и автоматически добавить найденные связи.","parameters":{"type":"object","properties":{"title":{"type":"string"},"content":{"type":"string"}},"required":["title","content"]}}},
            {"type":"function","function":{"name":"append_note","description":"Дополнить существующую заметку или конкретный heading.","parameters":{"type":"object","properties":{"path":{"type":"string"},"content":{"type":"string"},"heading":{"type":"string"}},"required":["path","content"]}}},
            {"type":"function","function":{"name":"log_health","description":"Добавить запись в личный health journal в Obsidian.","parameters":{"type":"object","properties":{"text":{"type":"string"}},"required":["text"]}}},
            {"type":"function","function":{"name":"search_vault","description":"Найти пользовательские данные в Obsidian серверным поиском.","parameters":{"type":"object","properties":{"query":{"type":"string"}},"required":["query"]}}},
            {"type":"function","function":{"name":"related_notes","description":"Найти связанные заметки для построения графа.","parameters":{"type":"object","properties":{"query":{"type":"string"},"limit":{"type":"integer"}},"required":["query"]}}},
        ]
