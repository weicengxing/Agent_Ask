from __future__ import annotations

from typing import Any, Literal, TypedDict

from langgraph.graph import END, StateGraph

from task_agent.agent.planner import DeterministicPlanner
from task_agent.agent.retrieval import RunbookRetriever
from task_agent.config import Settings
from task_agent.models import ApprovalDecision, PlanStep, TaskRequest, TaskStatus
from task_agent.storage import AgentStore
from task_agent.tools.base import ToolRegistry
from task_agent.tools.registry import build_tool_registry


class AgentState(TypedDict, total=False):
    request: dict[str, Any]
    status: str
    runbook_hits: list[dict[str, Any]]
    plan: list[dict[str, Any]]
    next_step_index: int
    evidence: list[dict[str, Any]]
    pending_approval: bool
    approval_required_for: dict[str, Any] | None
    final_answer: str
    error: str | None


class TaskAgentWorkflow:
    def __init__(
        self,
        settings: Settings,
        store: AgentStore | None = None,
        registry: ToolRegistry | None = None,
        retriever: RunbookRetriever | None = None,
    ):
        self.settings = settings
        self.store = store or AgentStore(settings.resolved_database_path)
        business_db_path = settings.resolved_database_path.with_name("business.db")
        self.registry = registry or build_tool_registry(business_db_path)
        self.retriever = retriever or RunbookRetriever(settings.resolved_runbook_dir)
        self.planner = DeterministicPlanner(self.registry)
        self.graph = self._build_graph()

    def start_task(self, request: TaskRequest) -> dict[str, Any]:
        existing = self.store.get_task(request.request_id)
        if existing is not None:
            return self.resume_task(request.request_id)

        state: AgentState = {
            "request": request.model_dump(),
            "status": TaskStatus.RECEIVED.value,
            "runbook_hits": [],
            "plan": [],
            "next_step_index": 0,
            "evidence": [],
            "pending_approval": False,
            "approval_required_for": None,
            "final_answer": "",
            "error": None,
        }
        self.store.create_or_update_task(request, TaskStatus.RECEIVED, dict(state))
        self.store.add_audit_event(request.request_id, "task_received", request.model_dump())
        return self.graph.invoke(state)

    def resume_task(self, request_id: str) -> dict[str, Any]:
        task = self.store.get_task(request_id)
        if task is None:
            raise ValueError(f"Task {request_id} not found")
        return self.graph.invoke(task["state"])

    def approve_task(self, decision: ApprovalDecision) -> dict[str, Any]:
        self.store.save_approval(decision)
        self.store.add_audit_event(
            decision.request_id,
            "approval_decision",
            decision.model_dump(mode="json"),
        )
        return self.resume_task(decision.request_id)

    def _build_graph(self):
        graph = StateGraph(AgentState)
        graph.add_node("retrieve_runbooks", self._retrieve_runbooks)
        graph.add_node("plan", self._plan)
        graph.add_node("execute_next_step", self._execute_next_step)
        graph.add_node("wait_for_approval", self._wait_for_approval)
        graph.add_node("close", self._close)
        graph.add_node("fail", self._fail)

        graph.set_entry_point("retrieve_runbooks")
        graph.add_edge("retrieve_runbooks", "plan")
        graph.add_edge("plan", "execute_next_step")
        graph.add_conditional_edges(
            "execute_next_step",
            self._route_after_execute,
            {
                "execute_next_step": "execute_next_step",
                "wait_for_approval": "wait_for_approval",
                "close": "close",
                "fail": "fail",
            },
        )
        graph.add_conditional_edges(
            "wait_for_approval",
            self._route_after_approval,
            {
                "execute_next_step": "execute_next_step",
                "end": END,
                "fail": "fail",
            },
        )
        graph.add_edge("close", END)
        graph.add_edge("fail", END)
        return graph.compile()

    def _request(self, state: AgentState) -> TaskRequest:
        return TaskRequest.model_validate(state["request"])

    def _persist(
        self, state: AgentState, status: TaskStatus, event: str, payload: dict[str, Any]
    ) -> None:
        request = self._request(state)
        state["status"] = status.value
        self.store.update_state(request.request_id, status, dict(state))
        self.store.add_audit_event(request.request_id, event, payload)

    def _retrieve_runbooks(self, state: AgentState) -> AgentState:
        request = self._request(state)
        if state.get("runbook_hits"):
            return state
        hits = self.retriever.retrieve(f"{request.title}\n{request.description}")
        state["runbook_hits"] = hits
        self._persist(state, TaskStatus.RUNNING, "runbooks_retrieved", {"hits": hits})
        return state

    def _plan(self, state: AgentState) -> AgentState:
        if state.get("plan"):
            return state
        request = self._request(state)
        plan = self.planner.plan(request, state.get("runbook_hits", []))
        state["plan"] = [step.model_dump(mode="json") for step in plan]
        state["next_step_index"] = 0
        self._persist(state, TaskStatus.PLANNED, "plan_created", {"plan": state["plan"]})
        return state

    def _execute_next_step(self, state: AgentState) -> AgentState:
        request = self._request(state)
        plan = [PlanStep.model_validate(step) for step in state.get("plan", [])]
        index = state.get("next_step_index", 0)
        if index >= len(plan):
            return state

        step = plan[index]
        tool = self.registry.get(step.tool_name)
        if tool.requires_approval and not self._has_positive_approval(request.request_id):
            state["pending_approval"] = True
            state["approval_required_for"] = step.model_dump(mode="json")
            self._persist(
                state,
                TaskStatus.WAITING_APPROVAL,
                "approval_required",
                {"step": state["approval_required_for"]},
            )
            return state

        try:
            result = tool.invoke(request.request_id, self.store, step.arguments)
            evidence_item = {
                "tool": step.tool_name,
                "reason": step.reason,
                "risk": step.risk.value,
                "arguments": step.arguments,
                "result": result,
            }
            state.setdefault("evidence", []).append(evidence_item)
            state["next_step_index"] = index + 1
            state["pending_approval"] = False
            state["approval_required_for"] = None
            self._persist(
                state,
                TaskStatus.RUNNING,
                "tool_executed",
                evidence_item,
            )
        except Exception as exc:
            state["error"] = f"{step.tool_name} failed: {exc}"
            self._persist(
                state,
                TaskStatus.FAILED,
                "tool_failed",
                {"tool": step.tool_name, "error": str(exc), "arguments": step.arguments},
            )
        return state

    def _wait_for_approval(self, state: AgentState) -> AgentState:
        request = self._request(state)
        decision = self.store.get_approval(request.request_id)
        if decision is None:
            self._persist(
                state,
                TaskStatus.WAITING_APPROVAL,
                "approval_waiting",
                {"step": state.get("approval_required_for")},
            )
            return state
        if not decision.approved:
            state["pending_approval"] = False
            state["error"] = f"Approval rejected by {decision.approver}: {decision.note}"
            self._persist(
                state,
                TaskStatus.FAILED,
                "approval_rejected",
                decision.model_dump(mode="json"),
            )
            return state
        state["pending_approval"] = False
        self._persist(
            state,
            TaskStatus.RUNNING,
            "approval_accepted",
            decision.model_dump(mode="json"),
        )
        return state

    def _close(self, state: AgentState) -> AgentState:
        evidence = state.get("evidence", [])
        pr_urls = [
            item["result"]["url"]
            for item in evidence
            if item.get("tool") == "github_create_pull_request" and "url" in item.get("result", {})
        ]
        degraded = [
            item["result"].get("incident")
            for item in evidence
            if item.get("tool") == "payment_provider_health_check"
        ]
        state["final_answer"] = (
            "Investigation completed. Root cause points to provider callback latency exceeding "
            "payment-service timeout. Evidence collected from GitHub, Jira, order database, and "
            f"provider health check. Remediation PR: {pr_urls[0] if pr_urls else 'not created'}. "
            f"Provider signal: {degraded[0] if degraded else 'n/a'}."
        )
        self._persist(
            state,
            TaskStatus.COMPLETED,
            "task_completed",
            {"final_answer": state["final_answer"]},
        )
        return state

    def _fail(self, state: AgentState) -> AgentState:
        self._persist(
            state,
            TaskStatus.FAILED,
            "task_failed",
            {"error": state.get("error", "unknown error")},
        )
        return state

    def _route_after_execute(
        self, state: AgentState
    ) -> Literal["execute_next_step", "wait_for_approval", "close", "fail"]:
        if state.get("error"):
            return "fail"
        if state.get("pending_approval"):
            return "wait_for_approval"
        if state.get("next_step_index", 0) >= len(state.get("plan", [])):
            return "close"
        return "execute_next_step"

    def _route_after_approval(
        self, state: AgentState
    ) -> Literal["execute_next_step", "end", "fail"]:
        if state.get("error"):
            return "fail"
        if state.get("pending_approval"):
            return "end"
        return "execute_next_step"

    def _has_positive_approval(self, request_id: str) -> bool:
        decision = self.store.get_approval(request_id)
        return bool(decision and decision.approved)
