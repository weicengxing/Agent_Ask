# Interview Guide

## 30-second pitch

我做了一个可执行任务 Agent 平台，不只是聊天机器人。它能接收排障任务，先用 LlamaIndex 检索 runbook，再用 LangGraph 编排任务状态机，按 function calling schema 调 GitHub、Jira、数据库和外部 API 工具。低风险读操作自动执行，高风险写操作必须等待人工审批。整个过程有 SQLite 状态持久化、工具级重试、审计日志和失败恢复。

## Demo Script

```powershell
python -m task_agent.cli demo interview-001
python -m task_agent.cli audit interview-001
python -m task_agent.cli tool-calls interview-001
python -m task_agent.cli approve interview-001 --approver tech-lead
python -m task_agent.cli audit interview-001
python -m task_agent.cli tools
```

You can also run the API:

```powershell
uvicorn task_agent.api:app --reload --host 127.0.0.1 --port 8000
```

## What to emphasize

1. **Agent 边界**：LLM/Planner 只能产出计划，真正执行走 Tool Registry。
2. **权限控制**：高风险工具 `github_create_pull_request` 要审批。
3. **可靠性**：外部 API timeout 会重试，并记录失败尝试。
4. **可恢复**：任务状态存在 SQLite，审批后可以 resume。
5. **可观测**：每个 node、tool call、approval 都有 audit event。
6. **可替换**：mock adapters 可以换成真实 GitHub/Jira/DB/API client。

## Questions You May Get

### 为什么 planner 是 deterministic，不直接接大模型？

为了让 demo 离线、稳定、可测试。工程上 planner 的输出结构已经对齐 function calling schema，真实生产只需要把 `DeterministicPlanner` 替换成 LLM planner，但执行边界、审批、重试和审计不用变。

### 如果模型调用错工具怎么办？

模型不直接执行工具。所有工具都经过 registry 校验和 risk gate。写操作需要审批；读数据库只允许 SELECT；高风险工具需要 idempotency key 或人工确认。

### 如果执行到一半服务挂了怎么办？

workflow state 每一步都会落库。重启后通过 `resume_task` 读取 SQLite 里的 state，继续从等待审批或下一步执行。

### 怎么做线上监控？

按 request_id 打通 workflow event、tool_call、approval。核心指标包括 workflow duration、tool success rate、retry count、approval wait time、failed node distribution、high-risk tool frequency。

### 怎么做质量评估？

沉淀失败案例，做离线 eval：

- planner 是否选择了正确工具
- RAG 是否检索到正确 runbook
- 高风险动作是否被拦截
- final summary 是否包含证据链和 remediation

## Resume Bullet

可放到简历里的版本：

> 设计并实现可执行任务 Agent 平台，基于 LangGraph 编排任务状态机，结合 LlamaIndex 检索 runbook，通过 function-calling Tool Registry 调用 GitHub/Jira/数据库/外部 API；实现高风险操作审批、工具级重试、SQLite 状态恢复、审计日志和 MCP/FastAPI/CLI 多入口，支持故障排查与自动化修复 PR 场景。
