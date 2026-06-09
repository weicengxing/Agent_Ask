from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from task_agent.models import ApprovalDecision, TaskRequest
from task_agent.service import TaskAgentService

mcp = FastMCP("executable-task-agent")


@mcp.tool()
def start_task(request_id: str, title: str, description: str, requester: str = "mcp-user") -> str:
    """Start an executable task-agent workflow."""
    summary = TaskAgentService().start_task(
        TaskRequest(
            request_id=request_id,
            title=title,
            description=description,
            requester=requester,
        )
    )
    return summary.model_dump_json(indent=2)


@mcp.tool()
def approve_task(
    request_id: str, approver: str = "mcp-approver", approved: bool = True, note: str = ""
) -> str:
    """Approve or reject a waiting high-risk tool call."""
    summary = TaskAgentService().approve_task(
        ApprovalDecision(
            request_id=request_id,
            approver=approver,
            approved=approved,
            note=note,
        )
    )
    return summary.model_dump_json(indent=2)


@mcp.tool()
def get_task(request_id: str) -> str:
    """Get current task state."""
    return TaskAgentService().get_task(request_id).model_dump_json(indent=2)


@mcp.tool()
def get_audit_events(request_id: str) -> str:
    """Get audit events for a task."""
    events = TaskAgentService().audit_events(request_id)
    return str(events)


if __name__ == "__main__":
    mcp.run()

