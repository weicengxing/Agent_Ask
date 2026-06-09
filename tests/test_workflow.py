from __future__ import annotations

from pathlib import Path

from task_agent.agent.workflow import TaskAgentWorkflow
from task_agent.config import Settings
from task_agent.models import ApprovalDecision, TaskRequest, TaskStatus
from task_agent.service import TaskAgentService


def build_service(tmp_path: Path) -> TaskAgentService:
    settings = Settings(
        project_root=Path(__file__).resolve().parents[1],
        database_path=tmp_path / "agent.db",
        runbook_dir=Path(__file__).resolve().parents[1] / "data" / "runbooks",
    )
    return TaskAgentService(TaskAgentWorkflow(settings))


def test_workflow_pauses_for_approval_and_completes(tmp_path: Path) -> None:
    service = build_service(tmp_path)
    request = TaskRequest(
        request_id="test-001",
        title="Investigate payment callback failures from GitHub issue #42",
        description="Orders ORD-1001 and ORD-1002 remain pending after callback timeout.",
        requester="pytest",
    )

    waiting = service.start_task(request)

    assert waiting.status == TaskStatus.WAITING_APPROVAL
    assert waiting.pending_approval is True
    assert any(step.tool_name == "github_create_pull_request" for step in waiting.plan)
    assert any(item["tool"] == "payment_provider_health_check" for item in waiting.evidence)

    completed = service.approve_task(
        ApprovalDecision(
            request_id="test-001",
            approver="lead",
            approved=True,
            note="Looks safe",
        )
    )

    assert completed.status == TaskStatus.COMPLETED
    assert completed.pending_approval is False
    assert "Remediation PR" in completed.final_answer

    audit_events = service.audit_events("test-001")
    assert any(event["event_type"] == "approval_required" for event in audit_events)
    assert any(event["event_type"] == "task_completed" for event in audit_events)


def test_rejecting_approval_fails_task(tmp_path: Path) -> None:
    service = build_service(tmp_path)
    request = TaskRequest(
        request_id="test-002",
        title="Investigate payment callback failures",
        description="GitHub issue #42 says order ORD-1001 remains pending.",
        requester="pytest",
    )

    waiting = service.start_task(request)
    assert waiting.status == TaskStatus.WAITING_APPROVAL

    failed = service.approve_task(
        ApprovalDecision(
            request_id="test-002",
            approver="lead",
            approved=False,
            note="Need more evidence",
        )
    )

    assert failed.status == TaskStatus.FAILED
    assert "Approval rejected" in (failed.error or "")

