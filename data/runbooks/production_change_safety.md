# Production Change Safety

Before allowing an agent to make a production-impacting change:

- Require a human approver for write actions.
- Record the approver, timestamp, request id, tool name, and tool arguments.
- Prefer reversible changes.
- Link every code or config change to an issue or incident.
- Use dry-run mode when supported by the target system.

Retry guidance:

- Retry transient network errors with exponential backoff.
- Do not retry validation errors without changing the input.
- Do not retry non-idempotent writes unless an idempotency key is provided.

Recovery guidance:

- Persist workflow state after each major node.
- Persist tool call status before and after each attempt.
- On resume, continue from the pending approval or failed node instead of restarting blindly.

