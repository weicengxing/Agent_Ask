from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from task_agent.models import ApprovalDecision, TaskRequest, TaskSummary
from task_agent.service import TaskAgentService

app = FastAPI(title="Executable Task Agent Platform", version="0.1.0")
service = TaskAgentService()


class ApprovalPayload(BaseModel):
    approver: str
    approved: bool
    note: str = ""


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/tasks", response_model=TaskSummary)
def create_task(request: TaskRequest) -> TaskSummary:
    try:
        return service.start_task(request)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/tasks/{request_id}/resume", response_model=TaskSummary)
def resume_task(request_id: str) -> TaskSummary:
    try:
        return service.resume_task(request_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/tasks/{request_id}/approve", response_model=TaskSummary)
def approve_task(request_id: str, payload: ApprovalPayload) -> TaskSummary:
    try:
        decision = ApprovalDecision(request_id=request_id, **payload.model_dump())
        return service.approve_task(decision)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/tasks")
def list_tasks() -> list[dict]:
    return service.list_tasks()


@app.get("/tasks/{request_id}", response_model=TaskSummary)
def get_task(request_id: str) -> TaskSummary:
    try:
        return service.get_task(request_id)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/tasks/{request_id}/audit")
def audit(request_id: str) -> list[dict]:
    return service.audit_events(request_id)


@app.get("/tasks/{request_id}/tool-calls")
def tool_calls(request_id: str) -> list[dict]:
    return service.tool_calls(request_id)
