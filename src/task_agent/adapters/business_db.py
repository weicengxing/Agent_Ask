from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any


class BusinessDbAdapter:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.init_schema()

    def init_schema(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS orders (
                    order_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    amount_cents INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    callback_status TEXT NOT NULL,
                    last_error TEXT,
                    updated_at TEXT NOT NULL
                );
                """
            )
            existing = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
            if existing == 0:
                conn.executemany(
                    """
                    INSERT INTO orders (
                        order_id, user_id, amount_cents, status,
                        callback_status, last_error, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            "ORD-1001",
                            "U-9",
                            2599,
                            "PENDING",
                            "TIMEOUT",
                            "provider callback exceeded 2s timeout",
                            "2026-06-08T12:04:11Z",
                        ),
                        (
                            "ORD-1002",
                            "U-11",
                            4999,
                            "PENDING",
                            "TIMEOUT",
                            "provider callback exceeded 2s timeout",
                            "2026-06-08T12:05:41Z",
                        ),
                    ],
                )
            conn.commit()
        finally:
            conn.close()

    def query_order(self, order_id: str) -> dict[str, Any]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            row = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
        finally:
            conn.close()
        if row is None:
            raise ValueError(f"Order {order_id} not found")
        return dict(row)

    def run_readonly_query(self, sql: str, params: list[Any] | None = None) -> dict[str, Any]:
        normalized = sql.strip().lower()
        if not normalized.startswith("select"):
            raise ValueError("Only SELECT statements are allowed")
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute(sql, params or []).fetchall()
        finally:
            conn.close()
        return {"rows": [dict(row) for row in rows], "row_count": len(rows)}

