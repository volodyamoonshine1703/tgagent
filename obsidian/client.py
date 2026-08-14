from __future__ import annotations

import asyncio
import json
from urllib.parse import quote
from typing import Any

import requests


class ObsidianError(RuntimeError):
    pass


class ObsidianClient:
    """Thin async wrapper over Obsidian Local REST API.

    The plugin exposes server-side full-text search and structured JsonLogic
    search, so the client does not enumerate the vault for normal lookups.
    """

    def __init__(self, base_url: str, api_key: str, verify_tls: bool = False, timeout: float = 20):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.verify_tls = verify_tls
        self.timeout = timeout

    def _headers(self, content_type: str = "application/json", extra: dict[str, str] | None = None) -> dict[str, str]:
        h = {"Authorization": f"Bearer {self.api_key}", "Content-Type": content_type}
        if extra:
            h.update(extra)
        return h

    def _request_sync(self, method: str, path: str, **kwargs) -> requests.Response:
        content_type = kwargs.pop("content_type", "application/json")
        headers = self._headers(content_type, kwargs.pop("headers", None))
        try:
            r = requests.request(
                method,
                f"{self.base_url}{path}",
                headers=headers,
                timeout=self.timeout,
                verify=self.verify_tls,
                **kwargs,
            )
        except requests.RequestException as exc:
            raise ObsidianError(f"Obsidian недоступен: {exc}") from exc
        if not r.ok:
            raise ObsidianError(f"Obsidian HTTP {r.status_code}: {r.text[:500]}")
        return r

    async def status(self) -> dict[str, Any]:
        r = await asyncio.to_thread(self._request_sync, "GET", "/")
        try:
            return r.json()
        except ValueError:
            return {"status": r.text[:500]}

    async def read(self, path: str) -> str:
        encoded = quote(path.lstrip("/"), safe="/")
        r = await asyncio.to_thread(self._request_sync, "GET", f"/vault/{encoded}", content_type="text/markdown")
        return r.text

    async def read_heading(self, path: str, headings: list[str]) -> str:
        encoded = quote(path.lstrip("/"), safe="/")
        suffix = "/".join(["heading"] + [quote(h, safe="") for h in headings])
        r = await asyncio.to_thread(self._request_sync, "GET", f"/vault/{encoded}/{suffix}", content_type="text/markdown")
        return r.text

    async def write(self, path: str, content: str) -> None:
        encoded = quote(path.lstrip("/"), safe="/")
        await asyncio.to_thread(self._request_sync, "PUT", f"/vault/{encoded}", data=content.encode("utf-8"), content_type="text/markdown")

    async def append(self, path: str, content: str) -> None:
        encoded = quote(path.lstrip("/"), safe="/")
        await asyncio.to_thread(self._request_sync, "POST", f"/vault/{encoded}", data=content.encode("utf-8"), content_type="text/markdown")

    async def append_heading(self, path: str, heading: str, content: str) -> None:
        encoded = quote(path.lstrip("/"), safe="/")
        target = quote(heading, safe="")
        await asyncio.to_thread(self._request_sync, "POST", f"/vault/{encoded}/heading/{target}", data=content.encode("utf-8"), content_type="text/markdown")

    async def patch(self, path: str, instruction: dict[str, Any]) -> None:
        encoded = quote(path.lstrip("/"), safe="/")
        await asyncio.to_thread(self._request_sync, "PATCH", f"/vault/{encoded}", json=instruction)

    async def patch_frontmatter(self, path: str, key: str, value: Any, operation: str = "replace") -> None:
        await self.patch(path, {"targetType": "frontmatter", "target": key, "operation": operation, "value": value})

    async def delete(self, path: str) -> None:
        encoded = quote(path.lstrip("/"), safe="/")
        await asyncio.to_thread(self._request_sync, "DELETE", f"/vault/{encoded}")

    async def search_simple(self, query: str) -> Any:
        r = await asyncio.to_thread(self._request_sync, "POST", "/search/simple/", json={"query": query})
        try:
            return r.json()
        except ValueError:
            return {"raw": r.text}

    async def search(self, query: Any) -> Any:
        r = await asyncio.to_thread(self._request_sync, "POST", "/search/", json=query)
        try:
            return r.json()
        except ValueError:
            return {"raw": r.text}

    async def open(self, path: str) -> None:
        encoded = quote(path.lstrip("/"), safe="/")
        await asyncio.to_thread(self._request_sync, "POST", f"/open/{encoded}")
