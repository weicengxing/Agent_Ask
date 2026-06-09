from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class GitHubAdapter:
    issues: dict[int, dict[str, Any]] = field(
        default_factory=lambda: {
            42: {
                "number": 42,
                "title": "Payment callback timeout leaves orders pending",
                "body": "Orders ORD-1001 and ORD-1002 stayed PENDING after provider success. "
                "Logs show callback timeout at payment-service /callbacks/provider.",
                "labels": ["bug", "payments", "sev2"],
            }
        }
    )
    pull_requests: list[dict[str, Any]] = field(default_factory=list)

    def get_issue(self, repo: str, issue_number: int) -> dict[str, Any]:
        issue = self.issues.get(issue_number)
        if issue is None:
            raise ValueError(f"Issue #{issue_number} not found in {repo}")
        return {"repo": repo, **issue}

    def create_pull_request(
        self,
        repo: str,
        title: str,
        body: str,
        branch: str,
        files: dict[str, str],
    ) -> dict[str, Any]:
        pr = {
            "repo": repo,
            "number": len(self.pull_requests) + 101,
            "title": title,
            "body": body,
            "branch": branch,
            "files": files,
            "url": f"https://github.local/{repo}/pull/{len(self.pull_requests) + 101}",
        }
        self.pull_requests.append(pr)
        return pr

