# Architecture Notes

## Goal

This project demonstrates how to build an executable task agent as a backend system, not as a chatbot wrapper. The agent receives a work request, retrieves operational knowledge, plans tool calls, executes safe reads, pauses before high-risk writes, records audit events, and resumes after approval.

## Core Components

| Component | Responsibility | Interview talking point |
| --- | --- | --- |
| FastAPI / CLI / MCP | Multiple entry points into the same service layer | Shows clean API boundary and integration surface |
| LangGraph workflow | State machine for planning, retrieval, approval, execution, closure | Safer than an unbounded agent loop |
| LlamaIndex retriever | Retrieves runbooks/SOPs before execution | Keeps domain policy outside prompt code |
| Tool Registry | Function calling schemas, risk metadata, retry policy | Separates model planning from execution authority |
| Adapters | GitHub/Jira/business DB/external API integration | Mocked locally, replaceable in production |
| AgentStore | SQLite state, approval, audit, tool call records | Enables recovery and observability |

## Workflow

```mermaid
sequenceDiagram
    participant User
    participant API as API/CLI/MCP
    participant Graph as LangGraph
    participant KB as LlamaIndex
    participant Tools as Tool Registry
    participant Store as SQLite Store
    participant Approver

    User->>API: Create task
    API->>Graph: start_task(request)
    Graph->>KB: retrieve runbooks
    KB-->>Graph: SOP snippets
    Graph->>Graph: deterministic plan
    Graph->>Tools: execute low/medium risk tools
    Tools->>Store: record tool calls
    Graph->>Store: approval_required
    Graph-->>API: WAITING_APPROVAL
    Approver->>API: approve_task
    API->>Graph: resume
    Graph->>Tools: execute high-risk PR creation
    Graph->>Store: task_completed
    API-->>User: final summary
```

## Why LangGraph

A production agent should expose clear state transitions. LangGraph makes each phase explicit:

- `retrieve_runbooks`
- `plan`
- `execute_next_step`
- `wait_for_approval`
- `close`
- `fail`

This makes it easy to test behavior, pause at human checkpoints, and resume from stored state.

## Why Tool Registry

The registry gives every tool a contract:

- JSON schema for function calling
- risk level
- approval requirement
- retry policy
- handler implementation

In a real LLM planner, the same schema returned by `ToolRegistry.describe_for_function_calling()` can be passed to the model as available tools. This demo uses a deterministic planner so it can run offline and produce repeatable interview behavior.

## Failure Handling

The `payment_provider_health_check` adapter intentionally fails once with a timeout. The tool wrapper retries transient errors and records both failed and successful attempts. This is useful during interviews because you can show the audit log and explain why retry belongs in the tool execution layer, not inside the planner.

## Recovery

The workflow writes state after every major node. If the process exits after `WAITING_APPROVAL`, the user can call:

```powershell
task-agent approve demo-001 --approver tech-lead
```

The service reloads the stored state and resumes at the high-risk tool.

## Production Extensions

- Replace mock adapters with GitHub/Jira SDK clients.
- Add authN/authZ to FastAPI endpoints.
- Move SQLite to Postgres for concurrent workers.
- Add an outbox table for async tool execution.
- Add OpenTelemetry traces for node and tool spans.
- Add offline eval cases for planner quality and RAG retrieval precision.
- Add idempotency keys to every write tool.

