from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from task_agent.models import ApprovalDecision, TaskRequest, TaskStatus, ToolCallRecord, utc_now


class AgentStore:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    request_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    requester TEXT NOT NULL,
                    status TEXT NOT NULL,
                    state_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS approvals (
                    request_id TEXT PRIMARY KEY,
                    approver TEXT,
                    approved INTEGER,
                    note TEXT,
                    decided_at TEXT
                );

                CREATE TABLE IF NOT EXISTS audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    request_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS tool_calls (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    request_id TEXT NOT NULL,
                    tool_name TEXT NOT NULL,
                    arguments_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    risk TEXT NOT NULL,
                    attempt INTEGER NOT NULL,
                    duration_ms INTEGER,
                    result_json TEXT,
                    error TEXT,
                    created_at TEXT NOT NULL
                );
                """
            )

    def create_or_update_task(
        self, request: TaskRequest, status: TaskStatus, state: dict[str, Any]
    ) -> None:
        now = utc_now().isoformat()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO tasks (
                    request_id, title, description, requester, status,
                    state_json, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(request_id) DO UPDATE SET
                    title=excluded.title,
                    description=excluded.description,
                    requester=excluded.requester,
                    status=excluded.status,
                    state_json=excluded.state_json,
                    updated_at=excluded.updated_at
                """,
                (
                    request.request_id,
                    request.title,
                    request.description,
                    request.requester,
                    status.value,
                    json.dumps(state, ensure_ascii=False, default=str),
                    now,
                    now,
                ),
            )

    def update_state(self, request_id: str, status: TaskStatus, state: dict[str, Any]) -> None:
        now = utc_now().isoformat()
        with self.connect() as conn:
            conn.execute(
                "UPDATE tasks SET status = ?, state_json = ?, updated_at = ? WHERE request_id = ?",
                (
                    status.value,
                    json.dumps(state, ensure_ascii=False, default=str),
                    now,
                    request_id,
                ),
            )

    def get_task(self, request_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM tasks WHERE request_id = ?",
                (request_id,),
            ).fetchone()
        if row is None:
            return None
        data = dict(row)
        data["state"] = json.loads(data.pop("state_json"))
        return data

    def list_tasks(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT request_id, title, requester, status, created_at, updated_at FROM tasks "
                "ORDER BY updated_at DESC"
            ).fetchall()
        return [dict(row) for row in rows]

    def add_audit_event(self, request_id: str, event_type: str, payload: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO audit_events (request_id, event_type, payload_json, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    request_id,
                    event_type,
                    json.dumps(payload, ensure_ascii=False, default=str),
                    utc_now().isoformat(),
                ),
            )

    def list_audit_events(self, request_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM audit_events WHERE request_id = ? ORDER BY id ASC",
                (request_id,),
            ).fetchall()
        events = []
        for row in rows:
            data = dict(row)
            data["payload"] = json.loads(data.pop("payload_json"))
            events.append(data)
        return events

    def list_tool_calls(self, request_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM tool_calls WHERE request_id = ? ORDER BY id ASC",
                (request_id,),
            ).fetchall()
        calls = []
        for row in rows:
            data = dict(row)
            data["arguments"] = json.loads(data.pop("arguments_json"))
            result_json = data.pop("result_json")
            data["result"] = json.loads(result_json) if result_json else None
            calls.append(data)
        return calls

    def record_tool_call(self, record: ToolCallRecord) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO tool_calls (
                    request_id, tool_name, arguments_json, status, risk, attempt,
                    duration_ms, result_json, error, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.request_id,
                    record.tool_name,
                    json.dumps(record.arguments, ensure_ascii=False, default=str),
                    record.status,
                    record.risk.value,
                    record.attempt,
                    record.duration_ms,
                    json.dumps(record.result, ensure_ascii=False, default=str)
                    if record.result is not None
                    else None,
                    record.error,
                    record.created_at.isoformat(),
                ),
            )

    def save_approval(self, decision: ApprovalDecision) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO approvals (request_id, approver, approved, note, decided_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(request_id) DO UPDATE SET
                    approver=excluded.approver,
                    approved=excluded.approved,
                    note=excluded.note,
                    decided_at=excluded.decided_at
                """,
                (
                    decision.request_id,
                    decision.approver,
                    int(decision.approved),
                    decision.note,
                    decision.decided_at.isoformat(),
                ),
            )

    def get_approval(self, request_id: str) -> ApprovalDecision | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM approvals WHERE request_id = ?",
                (request_id,),
            ).fetchone()
        if row is None or row["approved"] is None:
            return None
        return ApprovalDecision(
            request_id=request_id,
            approver=row["approver"] or "unknown",
            approved=bool(row["approved"]),
            note=row["note"] or "",
            decided_at=row["decided_at"],
        )
