from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class JiraAdapter:
    tickets: dict[str, dict[str, Any]] = field(
        default_factory=lambda: {
            "PAY-17": {
                "key": "PAY-17",
                "summary": "Deploy payment-service callback retry timeout",
                "status": "In Progress",
                "recent_changes": [
                    "2026-06-08 payment-service timeout changed from 8s to 2s",
                    "2026-06-08 provider callback retry queue concurrency increased",
                ],
                "comments": [],
            }
        }
    )

    def search_tickets(self, query: str) -> dict[str, Any]:
        matches = [
            ticket
            for ticket in self.tickets.values()
            if query.lower() in ticket["summary"].lower() or query.lower() in ticket["key"].lower()
        ]
        if not matches and "payment" in query.lower():
            matches = list(self.tickets.values())
        return {"query": query, "tickets": matches}

    def add_comment(self, key: str, comment: str) -> dict[str, Any]:
        ticket = self.tickets.get(key)
        if ticket is None:
            raise ValueError(f"Jira ticket {key} not found")
        ticket["comments"].append(comment)
        return {"key": key, "comment_count": len(ticket["comments"]), "last_comment": comment}

