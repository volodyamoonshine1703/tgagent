from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class AgentIntent:
    kind: str
    args: dict[str, str]


class PersonalAgent:
    """Small deterministic tool router around the LLM.

    It intentionally does not grant the model arbitrary filesystem access.
    Write operations are exposed as narrow, explicit tools.
    """

    def parse(self, text: str) -> AgentIntent | None:
        raw = text.strip()
        lower = raw.lower()
        if lower.startswith("/task "):
            return AgentIntent("create_task", {"title": raw[6:].strip()})
        if lower.startswith("/note "):
            return AgentIntent("create_note", {"title": raw[6:].strip(), "content": ""})
        if lower.startswith("/health "):
            return AgentIntent("log_health", {"text": raw[8:].strip()})
        if lower.startswith("/vault "):
            return AgentIntent("search_vault", {"query": raw[7:].strip()})
        return None

    async def execute(self, intent: AgentIntent, tools) -> str:
        if intent.kind == "create_task":
            path = await tools.tasks.create(intent.args["title"])
            return f"✅ Задача создана: `{path}`"
        if intent.kind == "create_note":
            path = await tools.notes.create(intent.args["title"], intent.args.get("content", ""))
            return f"✅ Заметка создана: `{path}`"
        if intent.kind == "log_health":
            path = await tools.health.log_daily(intent.args["text"])
            return f"✅ Запись добавлена: `{path}`"
        if intent.kind == "search_vault":
            result = await tools.relevant_context(intent.args["query"])
            return result or "Ничего не найдено."
        raise ValueError("unknown tool")
