from __future__ import annotations

import asyncio
import base64
import json
from dataclasses import dataclass
from typing import Any, AsyncIterator

import requests


class AiTunnelError(RuntimeError):
    pass


@dataclass
class ChatResult:
    text: str
    model: str | None
    usage: dict[str, Any]
    raw: dict[str, Any]


class AiTunnelClient:
    def __init__(self, base_url: str, api_key: str, timeout: float = 90, cache_mode: str = "auto", cache_ttl: str = "1h"):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self.cache_mode = cache_mode
        self.cache_ttl = cache_ttl

    def _headers(self, accept: str = "application/json") -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json", "Accept": accept}

    def _request_sync(self, method: str, path: str, **kwargs) -> requests.Response:
        try:
            r = requests.request(method, f"{self.base_url}{path}", headers=self._headers(), timeout=self.timeout, **kwargs)
        except requests.RequestException as e:
            raise AiTunnelError(f"Сеть/таймаут AiTunnel: {e}") from e
        if not r.ok:
            detail = r.text[:1000]
            try:
                detail = r.json().get("error", {}).get("message", detail)
            except Exception:
                pass
            raise AiTunnelError(f"AiTunnel HTTP {r.status_code}: {detail}")
        return r

    async def models(self) -> list[dict[str, Any]]:
        r = await asyncio.to_thread(self._request_sync, "GET", "/v1/models")
        payload = r.json()
        return payload.get("data", []) if isinstance(payload, dict) else (payload if isinstance(payload, list) else [])

    def _cache_fields(self, model: str) -> dict[str, Any]:
        # AITUNNEL prompt caching is provider/model dependent. Do not force an
        # unsupported cache_control on models that rely on implicit caching.
        if self.cache_mode not in {"auto", "anthropic", "anthropic_1h"}:
            return {}
        lower = model.lower()
        if "claude" in lower or "anthropic" in lower:
            if self.cache_mode == "anthropic_1h" or self.cache_ttl == "1h":
                return {"cache_control": {"type": "ephemeral", "ttl": "1h"}}
            return {"cache_control": {"type": "ephemeral"}}
        return {}

    async def chat(
        self,
        model: str,
        messages: list[dict[str, Any]],
        params: dict[str, Any],
        stream: bool = False,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: Any = None,
        session_id: str | None = None,
    ) -> ChatResult:
        body = {"model": model, "messages": messages, **{k: v for k, v in params.items() if v is not None}}
        if stream:
            body["stream"] = True
        if tools:
            body["tools"] = tools
        if tool_choice is not None:
            body["tool_choice"] = tool_choice
        if session_id:
            body["session_id"] = session_id[:256]
        body.update(self._cache_fields(model))
        if stream:
            text, usage, raw = "", {}, {}
            async for piece, piece_usage, piece_raw in self.stream_chat(model, messages, params, tools, tool_choice, session_id):
                text += piece
                if piece_usage:
                    usage = piece_usage
                raw = piece_raw or raw
            return ChatResult(text, model, usage, raw)
        r = await asyncio.to_thread(self._request_sync, "POST", "/v1/chat/completions", json=body)
        payload = r.json()
        choices = payload.get("choices") or []
        msg = (choices[0].get("message") or {}) if choices else {}
        return ChatResult(msg.get("content") or "", payload.get("model", model), payload.get("usage") or {}, payload)

    async def stream_chat(
        self,
        model: str,
        messages: list[dict[str, Any]],
        params: dict[str, Any],
        tools: list[dict[str, Any]] | None = None,
        tool_choice: Any = None,
        session_id: str | None = None,
    ) -> AsyncIterator[tuple[str, dict[str, Any] | None, dict[str, Any] | None]]:
        body = {"model": model, "messages": messages, "stream": True, **{k: v for k, v in params.items() if v is not None}}
        if tools:
            body["tools"] = tools
        if tool_choice is not None:
            body["tool_choice"] = tool_choice
        if session_id:
            body["session_id"] = session_id[:256]
        body.update(self._cache_fields(model))
        q: asyncio.Queue = asyncio.Queue()

        def worker():
            try:
                with requests.post(f"{self.base_url}/v1/chat/completions", headers=self._headers("text/event-stream"), json=body, timeout=self.timeout, stream=True) as r:
                    if not r.ok:
                        raise AiTunnelError(f"AiTunnel HTTP {r.status_code}: {r.text[:500]}")
                    for line in r.iter_lines(decode_unicode=True):
                        if not line or not line.startswith("data:"):
                            continue
                        raw = line[5:].strip()
                        if raw == "[DONE]":
                            q.put_nowait((None, None, None)); return
                        try:
                            obj = json.loads(raw)
                        except json.JSONDecodeError:
                            continue
                        usage = obj.get("usage")
                        delta = ((obj.get("choices") or [{}])[0].get("delta") or {}).get("content") or ""
                        q.put_nowait((delta, usage, obj))
            except Exception as e:
                q.put_nowait(e)

        task = asyncio.create_task(asyncio.to_thread(worker))
        try:
            while True:
                item = await q.get()
                if isinstance(item, Exception):
                    raise item
                text, usage, raw = item
                if text is None:
                    break
                yield text, usage, raw
        finally:
            if not task.done():
                task.cancel()

    async def stats_summary(self) -> dict[str, Any]:
        r = await asyncio.to_thread(self._request_sync, "GET", "/v1/aitunnel/stats/summary")
        return r.json()

    async def send_pdf(self, model: str, prompt: str, pdf_path: str, params: dict[str, Any], session_id: str | None = None) -> ChatResult:
        data = base64.b64encode(open(pdf_path, "rb").read()).decode("ascii")
        messages = [{"role": "user", "content": [{"type": "text", "text": prompt}, {"type": "file", "file": {"filename": pdf_path.rsplit("/", 1)[-1], "file_data": f"data:application/pdf;base64,{data}"}}]}]
        return await self.chat(model, messages, params, session_id=session_id)
