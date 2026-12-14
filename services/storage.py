"""SQLite storage layer for monitors, check history, and incidents."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Iterator, List, Optional


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class MonitorStorage:
    """SQLite persistence for uptime monitors, checks, and incidents."""

    def __init__(self, db_path: str = "uptime.db") -> None:
        self.db_path = db_path
        self._init_schema()

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS monitors (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    url TEXT NOT NULL,
                    method TEXT NOT NULL DEFAULT 'GET',
                    expected_status INTEGER NOT NULL DEFAULT 200,
                    interval_sec INTEGER NOT NULL DEFAULT 60,
                    timeout_sec INTEGER NOT NULL DEFAULT 10,
                    active INTEGER NOT NULL DEFAULT 1,
                    status TEXT NOT NULL DEFAULT 'UNKNOWN',
                    last_latency_ms REAL,
                    last_status_code INTEGER,
                    last_error TEXT,
                    last_checked_at TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS check_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    monitor_id INTEGER NOT NULL,
                    is_up INTEGER NOT NULL,
                    status_code INTEGER,
                    latency_ms REAL,
                    error TEXT,
                    checked_at TEXT NOT NULL,
                    FOREIGN KEY (monitor_id) REFERENCES monitors(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS incidents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    monitor_id INTEGER NOT NULL,
                    monitor_name TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (monitor_id) REFERENCES monitors(id) ON DELETE CASCADE
                );
                """
            )

    def create_monitor(
        self,
        name: str,
        url: str,
        method: str = "GET",
        expected_status: int = 200,
        interval_sec: int = 60,
        timeout_sec: int = 10,
    ) -> Dict[str, Any]:
        now = utc_now_iso()
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO monitors (name, url, method, expected_status, interval_sec, timeout_sec, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (name, url, method.upper(), expected_status, interval_sec, timeout_sec, now),
            )
            monitor_id = cur.lastrowid
        return self.get_monitor(int(monitor_id))  # type: ignore[return-value]

    def list_monitors(self) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM monitors ORDER BY id DESC").fetchall()
            monitors = [dict(r) for r in rows]
            for m in monitors:
                stats = conn.execute(
                    """
                    SELECT COUNT(*) AS total,
                           SUM(CASE WHEN is_up = 1 THEN 1 ELSE 0 END) AS up_count,
                           AVG(CASE WHEN is_up = 1 THEN latency_ms END) AS avg_latency
                    FROM (
                        SELECT is_up, latency_ms FROM check_logs
                        WHERE monitor_id = ?
                        ORDER BY id DESC LIMIT 100
                    )
                    """,
                    (m["id"],),
                ).fetchone()
                total = stats["total"] or 0
                up_count = stats["up_count"] or 0
                m["uptime_pct"] = round((up_count / total) * 100, 2) if total else 100.0
                m["avg_latency_ms"] = (
                    round(float(stats["avg_latency"]), 1) if stats["avg_latency"] is not None else None
                )
                m["total_checks"] = total
            return monitors

    def get_monitor(self, monitor_id: int) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM monitors WHERE id = ?", (monitor_id,)).fetchone()
            return dict(row) if row else None

    def toggle_monitor(self, monitor_id: int) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute("SELECT active FROM monitors WHERE id = ?", (monitor_id,)).fetchone()
            if not row:
                return None
            new_active = 0 if row["active"] else 1
            conn.execute("UPDATE monitors SET active = ? WHERE id = ?", (new_active, monitor_id))
        return self.get_monitor(monitor_id)

    def delete_monitor(self, monitor_id: int) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM monitors WHERE id = ?", (monitor_id,))
            return cur.rowcount > 0

    def record_check(
        self,
        monitor_id: int,
        is_up: bool,
        status_code: Optional[int],
        latency_ms: Optional[float],
        error: Optional[str],
    ) -> Optional[str]:
        """Store check result and return transition event ('DOWN' or 'RECOVERED') if state changed."""
        now = utc_now_iso()
        new_status = "UP" if is_up else "DOWN"
        transition: Optional[str] = None

        with self._conn() as conn:
            row = conn.execute("SELECT name, status FROM monitors WHERE id = ?", (monitor_id,)).fetchone()
            if not row:
                return None
            prev_status = row["status"]
            monitor_name = row["name"]

            if prev_status in {"UP", "UNKNOWN"} and new_status == "DOWN":
                transition = "DOWN"
            elif prev_status == "DOWN" and new_status == "UP":
                transition = "RECOVERED"

            conn.execute(
                """
                UPDATE monitors
                SET status = ?, last_latency_ms = ?, last_status_code = ?, last_error = ?, last_checked_at = ?
                WHERE id = ?
                """,
                (new_status, latency_ms, status_code, error, now, monitor_id),
            )
            conn.execute(
                """
                INSERT INTO check_logs (monitor_id, is_up, status_code, latency_ms, error, checked_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (monitor_id, 1 if is_up else 0, status_code, latency_ms, error, now),
            )

            if transition:
                msg = (
                    f"{monitor_name} is DOWN ({error or f'HTTP {status_code}'})"
                    if transition == "DOWN"
                    else f"{monitor_name} RECOVERED (HTTP {status_code}, {latency_ms} ms)"
                )
                conn.execute(
                    """
                    INSERT INTO incidents (monitor_id, monitor_name, event_type, message, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (monitor_id, monitor_name, transition, msg, now),
                )
        return transition

    def list_checks(self, monitor_id: int, limit: int = 30) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM check_logs WHERE monitor_id = ? ORDER BY id DESC LIMIT ?",
                (monitor_id, max(1, min(limit, 200))),
            ).fetchall()
            return [dict(r) for r in rows]

    def list_incidents(self, limit: int = 30) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM incidents ORDER BY id DESC LIMIT ?",
                (max(1, min(limit, 100)),),
            ).fetchall()
            return [dict(r) for r in rows]
