from __future__ import annotations

from dataclasses import dataclass

from aitunnel.client import AiTunnelClient, AiTunnelError, ChatResult


@dataclass(frozen=True)
class ExecutionRequest:
    model: str
    messages: list[dict[str, str]]
    params: dict


class ExecutionStrategy:
    async def execute(self, request: ExecutionRequest) -> ChatResult:
        raise NotImplementedError


class RealtimeStrategy(ExecutionStrategy):
    def __init__(self, client: AiTunnelClient):
        self.client = client

    async def execute(self, request: ExecutionRequest) -> ChatResult:
        return await self.client.chat(request.model, request.messages, request.params, stream=False)


class FlexStrategy(ExecutionStrategy):
    def __init__(self, client: AiTunnelClient):
        self.client = client

    async def execute(self, request: ExecutionRequest) -> ChatResult:
        params = dict(request.params)
        params["service_tier"] = "flex"
        return await self.client.chat(request.model, request.messages, params, stream=False)


class BatchStrategy(ExecutionStrategy):
    async def execute(self, request: ExecutionRequest) -> ChatResult:
        raise AiTunnelError("Batch API не активирован: endpoint/contract не подтверждён конфигурацией.")
