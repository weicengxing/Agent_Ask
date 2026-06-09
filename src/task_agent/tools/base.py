from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from time import perf_counter, sleep
from typing import Any

from pydantic import BaseModel, Field

from task_agent.models import RiskLevel, ToolCallRecord
from task_agent.storage import AgentStore


class RetryPolicy(BaseModel):
    max_attempts: int = 2
    backoff_seconds: float = 0.05
    retryable_errors: tuple[type[Exception], ...] = Field(
        default=(TimeoutError, ConnectionError), exclude=True
    )

    model_config = {"arbitrary_types_allowed": True}


@dataclass
class ToolDefinition:
    name: str
    description: str
    input_schema: dict[str, Any]
    risk: RiskLevel
    handler: Callable[..., dict[str, Any]]
    retry_policy: RetryPolicy
    requires_approval: bool = False

    def invoke(
        self, request_id: str, store: AgentStore, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        attempts = self.retry_policy.max_attempts
        for attempt in range(1, attempts + 1):
            start = perf_counter()
            try:
                result = self.handler(**arguments)
                duration_ms = int((perf_counter() - start) * 1000)
                store.record_tool_call(
                    ToolCallRecord(
                        request_id=request_id,
                        tool_name=self.name,
                        arguments=arguments,
                        status="success",
                        risk=self.risk,
                        attempt=attempt,
                        duration_ms=duration_ms,
                        result=result,
                    )
                )
                return result
            except Exception as exc:
                duration_ms = int((perf_counter() - start) * 1000)
                store.record_tool_call(
                    ToolCallRecord(
                        request_id=request_id,
                        tool_name=self.name,
                        arguments=arguments,
                        status="failed",
                        risk=self.risk,
                        attempt=attempt,
                        duration_ms=duration_ms,
                        error=str(exc),
                    )
                )
                if attempt == attempts or not isinstance(exc, self.retry_policy.retryable_errors):
                    raise
                sleep(self.retry_policy.backoff_seconds * attempt)

        raise RuntimeError(f"Tool {self.name} failed without raising a concrete error")


class ToolRegistry:
    def __init__(self, tools: list[ToolDefinition]):
        self._tools = {tool.name: tool for tool in tools}

    def get(self, name: str) -> ToolDefinition:
        if name not in self._tools:
            raise KeyError(f"Unknown tool: {name}")
        return self._tools[name]

    def describe_for_function_calling(self) -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.input_schema,
                },
                "risk": tool.risk.value,
                "requires_approval": tool.requires_approval,
            }
            for tool in self._tools.values()
        ]

    def names(self) -> list[str]:
        return sorted(self._tools)
