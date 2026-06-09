from __future__ import annotations

import json

import typer
from rich.console import Console
from rich.table import Table

from task_agent.models import ApprovalDecision, TaskRequest
from task_agent.service import TaskAgentService

app = typer.Typer(help="Executable task agent demo CLI")
console = Console()


def _service() -> TaskAgentService:
    return TaskAgentService()


@app.command()
def demo(
    request_id: str = typer.Argument("demo-001", help="Idempotency key and workflow id"),
) -> None:
    """Run the payment callback investigation demo until approval is required."""
    request = TaskRequest(
        request_id=request_id,
        title="Investigate payment callback failures from GitHub issue #42",
        description=(
            "GitHub issue #42 says orders ORD-1001 and ORD-1002 remain pending after "
            "callback timeout. Investigate root cause and prepare remediation."
        ),
        requester="interview-demo",
    )
    summary = _service().start_task(request)
    console.print(summary.model_dump_json(indent=2))
    if summary.pending_approval:
        console.print(
            "\n[bold yellow]Approval required.[/bold yellow] Run: "
            f"task-agent approve {request_id} --approver tech-lead"
        )


@app.command()
def approve(request_id: str, approver: str = "tech-lead", note: str = "Approved for demo") -> None:
    """Approve a waiting high-risk action and resume the workflow."""
    decision = ApprovalDecision(
        request_id=request_id,
        approver=approver,
        approved=True,
        note=note,
    )
    summary = _service().approve_task(decision)
    console.print(summary.model_dump_json(indent=2))


@app.command()
def reject(request_id: str, approver: str = "tech-lead", note: str = "Rejected") -> None:
    """Reject a waiting high-risk action."""
    decision = ApprovalDecision(
        request_id=request_id,
        approver=approver,
        approved=False,
        note=note,
    )
    summary = _service().approve_task(decision)
    console.print(summary.model_dump_json(indent=2))


@app.command()
def resume(request_id: str) -> None:
    """Resume a stored workflow."""
    summary = _service().resume_task(request_id)
    console.print(summary.model_dump_json(indent=2))


@app.command("list")
def list_tasks() -> None:
    """List recent tasks."""
    rows = _service().list_tasks()
    table = Table("request_id", "title", "requester", "status", "updated_at")
    for row in rows:
        table.add_row(
            row["request_id"],
            row["title"],
            row["requester"],
            row["status"],
            row["updated_at"],
        )
    console.print(table)


@app.command()
def audit(request_id: str) -> None:
    """Print audit events for a task."""
    events = _service().audit_events(request_id)
    console.print(json.dumps(events, ensure_ascii=False, indent=2))


@app.command("tool-calls")
def tool_calls(request_id: str) -> None:
    """Print tool call attempts, including retry failures."""
    calls = _service().tool_calls(request_id)
    console.print(json.dumps(calls, ensure_ascii=False, indent=2))


@app.command()
def tools() -> None:
    """Print function-calling tool schemas."""
    console.print(json.dumps(_service().tool_schemas(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    app()
