from __future__ import annotations

from task_agent.agent.workflow import TaskAgentWorkflow
from task_agent.config import get_settings
from task_agent.models import ApprovalDecision, TaskRequest, TaskStatus, TaskSummary
from task_agent.storage import AgentStore


class TaskAgentService:
    def __init__(self, workflow: TaskAgentWorkflow | None = None):
        settings = get_settings()
        self.workflow = workflow or TaskAgentWorkflow(settings)
        self.store: AgentStore = self.workflow.store

    def start_task(self, request: TaskRequest) -> TaskSummary:
        self.workflow.start_task(request)
        return self.get_task(request.request_id)

    def approve_task(self, decision: ApprovalDecision) -> TaskSummary:
        self.workflow.approve_task(decision)
        return self.get_task(decision.request_id)

    def resume_task(self, request_id: str) -> TaskSummary:
        self.workflow.resume_task(request_id)
        return self.get_task(request_id)

    def get_task(self, request_id: str) -> TaskSummary:
        task = self.store.get_task(request_id)
        if task is None:
            raise ValueError(f"Task {request_id} not found")
        state = task["state"]
        request = TaskRequest.model_validate(state["request"])
        return TaskSummary(
            request_id=request.request_id,
            status=TaskStatus(task["status"]),
            title=request.title,
            description=request.description,
            requester=request.requester,
            plan=state.get("plan", []),
            evidence=state.get("evidence", []),
            final_answer=state.get("final_answer", ""),
            pending_approval=state.get("pending_approval", False),
            error=state.get("error"),
        )

    def list_tasks(self) -> list[dict]:
        return self.store.list_tasks()

    def audit_events(self, request_id: str) -> list[dict]:
        return self.store.list_audit_events(request_id)

    def tool_calls(self, request_id: str) -> list[dict]:
        return self.store.list_tool_calls(request_id)

    def tool_schemas(self) -> list[dict]:
        return self.workflow.registry.describe_for_function_calling()
