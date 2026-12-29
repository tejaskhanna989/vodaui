"""SQLite-backed installed application registry, logs and install journal."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class AppRegistry:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS apps (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    version TEXT NOT NULL,
                    icon TEXT,
                    build_type TEXT NOT NULL,
                    executable TEXT,
                    permissions TEXT NOT NULL,
                    dependencies TEXT NOT NULL,
                    install_dir TEXT NOT NULL,
                    signature_key_id TEXT,
                    package_sha256 TEXT NOT NULL,
                    installed_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    app_id TEXT NOT NULL,
                    level TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS journal (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    op TEXT NOT NULL,
                    app_id TEXT NOT NULL,
                    target_dir TEXT NOT NULL,
                    backup_dir TEXT,
                    state TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30)
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def _row(row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        data = dict(row)
        data["permissions"] = json.loads(data["permissions"])
        data["dependencies"] = json.loads(data["dependencies"])
        return data

    def get(self, app_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            return self._row(conn.execute("SELECT * FROM apps WHERE id=?", (app_id,)).fetchone())

    def list(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM apps ORDER BY id").fetchall()
        return [self._row(r) for r in rows]

    def installed_versions(self) -> dict[str, str]:
        return {row["id"]: row["version"] for row in self.list()}

    def upsert(self, record: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO apps (id, name, version, icon, build_type, executable,
                    permissions, dependencies, install_dir, signature_key_id,
                    package_sha256, installed_at, updated_at)
                VALUES (:id, :name, :version, :icon, :build_type, :executable,
                    :permissions, :dependencies, :install_dir, :signature_key_id,
                    :package_sha256, :installed_at, :updated_at)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name, version=excluded.version, icon=excluded.icon,
                    build_type=excluded.build_type, executable=excluded.executable,
                    permissions=excluded.permissions, dependencies=excluded.dependencies,
                    install_dir=excluded.install_dir, signature_key_id=excluded.signature_key_id,
                    package_sha256=excluded.package_sha256, updated_at=excluded.updated_at
                """,
                {
                    **record,
                    "permissions": json.dumps(record["permissions"], sort_keys=True),
                    "dependencies": json.dumps(record["dependencies"], sort_keys=True),
                },
            )

    def delete(self, app_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM apps WHERE id=?", (app_id,))
            return cur.rowcount > 0

    def add_log(self, app_id: str, level: str, message: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO logs (app_id, level, message, created_at) VALUES (?,?,?,?)",
                (app_id, level, message, now()),
            )

    def logs(self, app_id: str, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT app_id, level, message, created_at FROM logs WHERE app_id=? ORDER BY id DESC LIMIT ?",
                (app_id, max(1, min(limit, 1000))),
            ).fetchall()
        return list(reversed([dict(r) for r in rows]))

    def journal_start(self, op: str, app_id: str, target_dir: str, backup_dir: str | None) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO journal (op, app_id, target_dir, backup_dir, state, created_at) VALUES (?,?,?,?,?,?)",
                (op, app_id, target_dir, backup_dir, "in_progress", now()),
            )
            return int(cur.lastrowid)

    def journal_finish(self, journal_id: int, state: str) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE journal SET state=? WHERE id=?", (state, journal_id))

    def pending_journal(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM journal WHERE state='in_progress' ORDER BY id"
            ).fetchall()
        return [dict(r) for r in rows]
