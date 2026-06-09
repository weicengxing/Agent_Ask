# Payment Callback Failure Runbook

Symptoms:

- Order status remains `PENDING` after payment provider reports success.
- GitHub issues mention callback timeout, duplicate callback, or signature mismatch.
- Customer support sees paid orders that were not fulfilled.

Investigation steps:

1. Read the GitHub issue and extract order ids, error messages, and timestamps.
2. Check recent Jira deploy or incident tickets for payment-service changes.
3. Query the business database by order id and inspect callback status.
4. Call the payment provider health API before taking write actions.
5. If the callback endpoint is degraded, create a remediation PR and link it to the Jira incident.

Risk policy:

- Reading GitHub, Jira, database rows, and provider health is low risk.
- Creating Jira comments is medium risk.
- Creating a GitHub PR or changing business data is high risk and requires approval.

Verification:

- Confirm affected orders have a clear root cause.
- Confirm a PR or Jira action exists when code/config remediation is needed.
- Include all evidence and tool outputs in the final task summary.

