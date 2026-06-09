from __future__ import annotations

from pathlib import Path

from task_agent.adapters.business_db import BusinessDbAdapter
from task_agent.adapters.external_api import PaymentProviderAdapter
from task_agent.adapters.github import GitHubAdapter
from task_agent.adapters.jira import JiraAdapter
from task_agent.models import RiskLevel
from task_agent.tools.base import RetryPolicy, ToolDefinition, ToolRegistry


def build_tool_registry(db_path: Path) -> ToolRegistry:
    github = GitHubAdapter()
    jira = JiraAdapter()
    business_db = BusinessDbAdapter(db_path)
    payment_provider = PaymentProviderAdapter()

    return ToolRegistry(
        [
            ToolDefinition(
                name="github_get_issue",
                description="Read a GitHub issue by repository and issue number.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "repo": {"type": "string"},
                        "issue_number": {"type": "integer"},
                    },
                    "required": ["repo", "issue_number"],
                },
                risk=RiskLevel.LOW,
                handler=github.get_issue,
                retry_policy=RetryPolicy(max_attempts=1),
            ),
            ToolDefinition(
                name="jira_search_tickets",
                description="Search Jira tickets by keyword or issue key.",
                input_schema={
                    "type": "object",
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"],
                },
                risk=RiskLevel.LOW,
                handler=jira.search_tickets,
                retry_policy=RetryPolicy(max_attempts=1),
            ),
            ToolDefinition(
                name="business_db_query_order",
                description="Read one order from the business database.",
                input_schema={
                    "type": "object",
                    "properties": {"order_id": {"type": "string"}},
                    "required": ["order_id"],
                },
                risk=RiskLevel.LOW,
                handler=business_db.query_order,
                retry_policy=RetryPolicy(max_attempts=1),
            ),
            ToolDefinition(
                name="business_db_readonly_query",
                description="Run a readonly SELECT query against the business database.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "sql": {"type": "string"},
                        "params": {"type": "array", "items": {}},
                    },
                    "required": ["sql"],
                },
                risk=RiskLevel.MEDIUM,
                handler=business_db.run_readonly_query,
                retry_policy=RetryPolicy(max_attempts=1),
            ),
            ToolDefinition(
                name="payment_provider_health_check",
                description="Call the payment provider health endpoint.",
                input_schema={
                    "type": "object",
                    "properties": {"provider": {"type": "string"}},
                    "required": ["provider"],
                },
                risk=RiskLevel.LOW,
                handler=payment_provider.health_check,
                retry_policy=RetryPolicy(max_attempts=3, backoff_seconds=0.02),
            ),
            ToolDefinition(
                name="jira_add_comment",
                description="Add an investigation comment to a Jira ticket.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "key": {"type": "string"},
                        "comment": {"type": "string"},
                    },
                    "required": ["key", "comment"],
                },
                risk=RiskLevel.MEDIUM,
                handler=jira.add_comment,
                retry_policy=RetryPolicy(max_attempts=1),
            ),
            ToolDefinition(
                name="github_create_pull_request",
                description="Create a remediation pull request in GitHub.",
                input_schema={
                    "type": "object",
                    "properties": {
                        "repo": {"type": "string"},
                        "title": {"type": "string"},
                        "body": {"type": "string"},
                        "branch": {"type": "string"},
                        "files": {
                            "type": "object",
                            "additionalProperties": {"type": "string"},
                        },
                    },
                    "required": ["repo", "title", "body", "branch", "files"],
                },
                risk=RiskLevel.HIGH,
                handler=github.create_pull_request,
                retry_policy=RetryPolicy(max_attempts=1),
                requires_approval=True,
            ),
        ]
    )

