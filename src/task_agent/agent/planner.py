from __future__ import annotations

import re

from task_agent.models import PlanStep, RiskLevel, TaskRequest
from task_agent.tools.base import ToolRegistry

ORDER_PATTERN = re.compile(r"\bORD-\d+\b", re.IGNORECASE)
ISSUE_PATTERN = re.compile(r"#(\d+)")


class DeterministicPlanner:
    """A deterministic planner that emits function-call-shaped tool steps.

    In production this can be replaced by an LLM call that is constrained to the
    same tool schemas from ToolRegistry.describe_for_function_calling().
    """

    def __init__(self, registry: ToolRegistry):
        self.registry = registry

    def plan(self, request: TaskRequest, runbook_hits: list[dict[str, str]]) -> list[PlanStep]:
        text = f"{request.title}\n{request.description}"
        issue_number = self._extract_issue_number(text)
        order_ids = sorted(set(match.upper() for match in ORDER_PATTERN.findall(text)))
        if not order_ids:
            order_ids = ["ORD-1001", "ORD-1002"]

        plan = [
            PlanStep(
                tool_name="github_get_issue",
                arguments={"repo": "payments/payment-service", "issue_number": issue_number},
                reason="Collect the original bug report and affected order ids.",
                risk=RiskLevel.LOW,
            ),
            PlanStep(
                tool_name="jira_search_tickets",
                arguments={"query": "payment callback"},
                reason="Find recent payment-service deploys or incident tickets.",
                risk=RiskLevel.LOW,
            ),
        ]

        for order_id in order_ids:
            plan.append(
                PlanStep(
                    tool_name="business_db_query_order",
                    arguments={"order_id": order_id},
                    reason=f"Inspect callback state for {order_id}.",
                    risk=RiskLevel.LOW,
                )
            )

        plan.extend(
            [
                PlanStep(
                    tool_name="payment_provider_health_check",
                    arguments={"provider": "stripe-mock"},
                    reason="Check whether provider latency explains callback timeouts.",
                    risk=RiskLevel.LOW,
                ),
                PlanStep(
                    tool_name="jira_add_comment",
                    arguments={
                        "key": "PAY-17",
                        "comment": "Agent found payment callback timeout evidence. "
                        "Provider p95 latency exceeds service timeout; remediation PR requested.",
                    },
                    reason="Attach investigation evidence to the incident ticket.",
                    risk=RiskLevel.MEDIUM,
                ),
                PlanStep(
                    tool_name="github_create_pull_request",
                    arguments={
                        "repo": "payments/payment-service",
                        "title": "Increase provider callback timeout and add latency guardrail",
                        "body": "Root cause: provider callback p95 latency exceeded the 2s service "
                        "timeout after PAY-17. This PR raises timeout and adds an explicit metric.",
                        "branch": "agent/fix-payment-callback-timeout",
                        "files": {
                            "config/payment.yaml": "callback_timeout_ms: 5000\n"
                            "callback_latency_metric: true\n"
                        },
                    },
                    reason="Prepare a concrete remediation linked to the incident.",
                    risk=RiskLevel.HIGH,
                ),
            ]
        )

        allowed = set(self.registry.names())
        return [step for step in plan if step.tool_name in allowed]

    @staticmethod
    def _extract_issue_number(text: str) -> int:
        match = ISSUE_PATTERN.search(text)
        return int(match.group(1)) if match else 42

