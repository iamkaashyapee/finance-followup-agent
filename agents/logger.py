from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable, List, Optional


@dataclass(frozen=True)
class LogRow:
    id: int
    client: str
    invoice: str
    recipient: str
    stage: int
    tone: str
    status: str
    timestamp: str
    error_message: str


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _table_columns(conn: sqlite3.Connection, table: str) -> List[str]:
    cur = conn.execute(f"PRAGMA table_info({table})")
    return [r[1] for r in cur.fetchall()]


def ensure_db(db_path: str) -> None:
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS logs (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              client TEXT NOT NULL,
              invoice TEXT NOT NULL,
              recipient TEXT NOT NULL DEFAULT '',
              stage INTEGER NOT NULL,
              tone TEXT NOT NULL,
              status TEXT NOT NULL,
              timestamp TEXT NOT NULL,
              error_message TEXT NOT NULL DEFAULT ''
            )
            """
        )

        # Lightweight migration for older DBs (adds recipient + error_message).
        cols = _table_columns(conn, "logs")
        needs_migration = ("recipient" not in cols) or ("error_message" not in cols)
        if needs_migration:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS logs_v2 (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  client TEXT NOT NULL,
                  invoice TEXT NOT NULL,
                  recipient TEXT NOT NULL DEFAULT '',
                  stage INTEGER NOT NULL,
                  tone TEXT NOT NULL,
                  status TEXT NOT NULL,
                  timestamp TEXT NOT NULL,
                  error_message TEXT NOT NULL DEFAULT ''
                )
                """
            )
            # Copy old rows (missing columns become defaults).
            if "recipient" in cols and "error_message" in cols:
                conn.execute(
                    """
                    INSERT INTO logs_v2 (id, client, invoice, recipient, stage, tone, status, timestamp, error_message)
                    SELECT id, client, invoice, recipient, stage, tone, status, timestamp, error_message
                    FROM logs
                    """
                )
            else:
                conn.execute(
                    """
                    INSERT INTO logs_v2 (id, client, invoice, recipient, stage, tone, status, timestamp, error_message)
                    SELECT id, client, invoice, '', stage, tone, status, timestamp, ''
                    FROM logs
                    """
                )
            conn.execute("DROP TABLE logs")
            conn.execute("ALTER TABLE logs_v2 RENAME TO logs")

        conn.commit()


def insert_log(
    db_path: str,
    *,
    client: str,
    invoice: str,
    recipient: str = "",
    stage: int,
    tone: str,
    status: str,
    error_message: str = "",
    timestamp: Optional[str] = None,
) -> None:
    ensure_db(db_path)
    ts = timestamp or _utc_now_iso()
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO logs (client, invoice, recipient, stage, tone, status, timestamp, error_message)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (client, invoice, recipient, int(stage), tone, status, ts, error_message),
        )
        conn.commit()


def fetch_logs(db_path: str, *, limit: int = 500) -> List[LogRow]:
    if not os.path.exists(db_path):
        return []
    ensure_db(db_path)
    with sqlite3.connect(db_path) as conn:
        cur = conn.execute(
            """
            SELECT id, client, invoice, recipient, stage, tone, status, timestamp, error_message
            FROM logs
            ORDER BY id DESC
            LIMIT ?
            """,
            (int(limit),),
        )
        rows = cur.fetchall()
    return [
        LogRow(
            id=r[0],
            client=r[1],
            invoice=r[2],
            recipient=r[3],
            stage=r[4],
            tone=r[5],
            status=r[6],
            timestamp=r[7],
            error_message=r[8],
        )
        for r in rows
    ]


def logs_to_dicts(rows: Iterable[LogRow]):
    return [r.__dict__ for r in rows]
