# Executable Task Agent Platform

一个面向面试讲解的生产化 Agent 项目：Agent 可以理解任务、检索 runbook、调用 GitHub/Jira/数据库/外部 API 工具、走审批门禁、写审计日志、自动重试，并支持失败恢复。

它刻意不是一个“炫技 demo”，而是一个可以讲工程权衡的后端项目：

- **Function calling / tool use**：统一 Tool Registry，工具有 schema、risk level、retry policy、audit log。
- **Workflow / Agent 编排**：使用 LangGraph 建模为 `plan -> retrieve -> risk -> approval -> execute -> verify -> close`。
- **MCP**：提供一个 MCP server，把 agent 能力暴露给 Claude Desktop / Cursor / 其他 MCP client。
- **LlamaIndex**：使用本地 runbook 文档做检索增强，任务执行前会检索 SOP 和故障处理手册。
- **生产化能力**：审批、人机协同、幂等 request id、SQLite 状态、审计日志、失败恢复、工具级重试、可观测事件流。

## 快速开始

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m task_agent.cli demo
python -m task_agent.cli tool-calls demo-001
python -m task_agent.cli approve demo-001 --approver tech-lead
```

启动 API：

```powershell
uvicorn task_agent.api:app --reload --host 127.0.0.1 --port 8000
```

启动 MCP server：

```powershell
python -m task_agent.mcp_server
```

运行测试：

```powershell
pytest
```

## 一个可讲的业务场景

> 用户反馈 GitHub issue 中的支付回调失败。Agent 需要查询 runbook，查看 Jira 变更，查询订单数据库，调用外部支付健康检查 API，必要时创建修复 PR，并在高风险动作前等待审批。

本项目默认使用 mock adapter，因此没有任何真实 token 也能跑通流程。你可以在面试时说明：

1. 真实生产环境只需要替换 `adapters/` 下的实现。
2. 工具入参、输出、耗时、错误、重试次数都会落审计日志。
3. 高风险工具调用必须经过审批，避免 Agent 直接改生产数据或发 PR。
4. workflow state 持久化在 SQLite 中，进程重启后可以继续恢复。

## 架构

```mermaid
flowchart LR
    User["User / API / MCP Client"] --> API["FastAPI / CLI / MCP"]
    API --> Graph["LangGraph Workflow"]
    Graph --> Planner["Planner"]
    Graph --> KB["LlamaIndex Runbook Retrieval"]
    Graph --> Risk["Risk + Approval Gate"]
    Graph --> Tools["Tool Registry"]
    Tools --> GitHub["GitHub Adapter"]
    Tools --> Jira["Jira Adapter"]
    Tools --> DB["SQLite Business DB"]
    Tools --> External["External API Adapter"]
    Graph --> Store["Agent State Store"]
    Tools --> Audit["Audit Log"]
    Store --> SQLite["SQLite"]
    Audit --> SQLite
```

## API 示例

```powershell
$body = @{
  request_id = "demo-001"
  title = "Investigate payment callback failures"
  description = "GitHub issue #42 says orders remain pending after callback timeout"
  requester = "interviewer"
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/tasks -ContentType "application/json" -Body $body
Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/tasks/demo-001
Invoke-RestMethod -Method Get -Uri http://127.0.0.1:8000/tasks/demo-001/tool-calls
```

审批：

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/tasks/demo-001/approve -ContentType "application/json" -Body '{"approver":"lead","approved":true}'
```

## 面试讲解重点

### 为什么不用一个 while loop 直接调工具？

因为生产环境需要可恢复、可观察、可测试的状态机。LangGraph 把每一步变成明确节点，状态结构稳定，失败时知道停在哪个节点，也方便插入审批、重试、人工确认和后续扩展。

### 线上会出什么问题？

- 模型误调用高风险工具，所以所有写操作必须过审批。
- 外部 API 抖动，所以工具层有 retry policy，并记录每次尝试。
- Agent 执行到一半进程重启，所以状态持久化到 SQLite，可以用 `resume_task` 继续。
- RAG 找错 runbook，所以检索结果会进入审计事件，方便回放和优化 chunk/metadata。
- 成本和延迟不可控，所以 workflow 中每个 node/tool 都记录耗时和状态。

### 怎么监控和优化？

- 按 request_id 串联任务、工具调用、审批、错误。
- 统计 tool success rate、retry count、approval wait time、workflow duration。
- 对失败案例做离线 eval，优化 planner prompt、runbook 文档和工具 schema。
- 对高频工具做缓存或批处理，对慢 API 做异步化和降级。

## 目录结构

```text
src/task_agent/
  adapters/        # mock GitHub/Jira/external API/business DB adapters
  agent/           # LangGraph workflow, planner, retrieval
  tools/           # tool schema, registry, retry and audit wrapper
  api.py           # FastAPI
  cli.py           # Typer CLI
  mcp_server.py    # MCP server
  storage.py       # SQLite state/audit/approval store
data/
  runbooks/        # LlamaIndex 检索文档
tests/
```
