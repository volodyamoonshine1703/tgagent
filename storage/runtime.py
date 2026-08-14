from __future__ import annotations

import asyncio
from collections import defaultdict, deque


class RuntimeState:
    """Tiny in-memory runtime cache. SQLite remains for durable operational data."""
    def __init__(self, context_limit: int = 20):
        self.context_limit = context_limit
        self._history: dict[tuple[int, int], deque[dict]] = defaultdict(lambda: deque(maxlen=context_limit))
        self._lock = asyncio.Lock()
        self._busy: set[int] = set()

    async def get_history(self, user_id: int, chat_id: int) -> list[dict]:
        async with self._lock:
            return list(self._history[(user_id, chat_id)])

    async def append(self, user_id: int, chat_id: int, message: dict) -> None:
        async with self._lock:
            self._history[(user_id, chat_id)].append(message)

    async def clear(self, user_id: int, chat_id: int) -> None:
        async with self._lock:
            self._history.pop((user_id, chat_id), None)

    async def acquire_user(self, user_id: int) -> bool:
        async with self._lock:
            if user_id in self._busy:
                return False
            self._busy.add(user_id)
            return True

    async def release_user(self, user_id: int) -> None:
        async with self._lock:
            self._busy.discard(user_id)
