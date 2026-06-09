from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(UTC)


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class TaskStatus(StrEnum):
    RECEIVED = "received"
    PLANNED = "planned"
    WAITING_APPROVAL = "waiting_approval"
    RUNNING = "running"
    FAILED = "failed"
    COMPLETED = "completed"


class TaskRequest(BaseModel):
    request_id: str = Field(min_length=3)
    title: str = Field(min_length=3)
    description: str = Field(min_length=5)
    requester: str = "demo-user"
    metadata: dict[str, Any] = Field(default_factory=dict)


class PlanStep(BaseModel):
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    reason: str
    risk: RiskLevel = RiskLevel.LOW


class ApprovalDecision(BaseModel):
    request_id: str
    approver: str
    approved: bool
    note: str = ""
    decided_at: datetime = Field(default_factory=utc_now)


class ToolCallRecord(BaseModel):
    request_id: str
    tool_name: str
    arguments: dict[str, Any]
    status: str
    risk: RiskLevel
    attempt: int
    duration_ms: int | None = None
    result: dict[str, Any] | None = None
    error: str | None = None
    created_at: datetime = Field(default_factory=utc_now)


class TaskSummary(BaseModel):
    request_id: str
    status: TaskStatus
    title: str
    description: str
    requester: str
    plan: list[PlanStep] = Field(default_factory=list)
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    final_answer: str = ""
    pending_approval: bool = False
    error: str | None = None
