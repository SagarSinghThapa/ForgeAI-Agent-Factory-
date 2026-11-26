"""Durable SQLite persistence store for runs, clarification drafts, and chat transcripts."""

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import threading
from typing import Any, Dict, Iterator, List, Optional

from forge.core.config import settings


def resolve_sqlite_path(database_url: Optional[str] = None) -> Path:
    """Resolve a SQLite filesystem Path from DATABASE_URL cleanly."""
    url = (database_url or settings.database_url or "sqlite:///./forge.db").strip()
    if url.startswith("sqlite:////"):
        raw = "/" + url[len("sqlite:////"):]
        return Path(raw)
    if url.startswith("sqlite:///"):
        rel = url[len("sqlite:///"):]
        p = Path(rel)
        if not p.is_absolute():
            p = Path(settings.workspace_root) / p
        return p.resolve()
    return Path(url).resolve()


class PersistenceStore:
    """Thread-safe single-instance SQLite store for ForgeAI restart recovery."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = Path(db_path) if db_path else resolve_sqlite_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            conn = sqlite3.connect(str(self.db_path), timeout=15.0, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            try:
                conn.execute("PRAGMA journal_mode=WAL;")
                conn.execute("PRAGMA foreign_keys=ON;")
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    worker_instance_id TEXT,
                    model_provider TEXT,
                    model_name TEXT,
                    max_iterations INTEGER DEFAULT 3,
                    min_eval_cases INTEGER DEFAULT 20,
                    brief_excerpt TEXT DEFAULT '',
                    error TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    heartbeat_at TEXT
                );

                CREATE TABLE IF NOT EXISTS clarification_drafts (
                    draft_id TEXT PRIMARY KEY,
                    brief TEXT NOT NULL,
                    model_provider TEXT NOT NULL,
                    model_name TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    consumed INTEGER NOT NULL DEFAULT 0,
                    consumed_at TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    conversation_id TEXT NOT NULL DEFAULT 'default',
                    sender TEXT NOT NULL,
                    text TEXT NOT NULL,
                    citations_json TEXT NOT NULL DEFAULT '[]',
                    refusal INTEGER NOT NULL DEFAULT 0,
                    refusal_reason TEXT,
                    latency_ms REAL DEFAULT 0.0,
                    tools_called_json TEXT NOT NULL DEFAULT '[]',
                    grounded INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_chat_run_conv ON chat_messages(run_id, conversation_id, id);
                """
            )

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    def upsert_run(
        self,
        run_id: str,
        status: str,
        worker_instance_id: Optional[str] = None,
        model_provider: Optional[str] = None,
        model_name: Optional[str] = None,
        max_iterations: int = 3,
        min_eval_cases: int = 20,
        brief_excerpt: str = "",
        error: Optional[str] = None,
        created_at: Optional[str] = None,
    ) -> None:
        now = self._now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO runs (
                    run_id, status, worker_instance_id, model_provider, model_name,
                    max_iterations, min_eval_cases, brief_excerpt, error,
                    created_at, updated_at, heartbeat_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(run_id) DO UPDATE SET
                    status = excluded.status,
                    worker_instance_id = COALESCE(excluded.worker_instance_id, runs.worker_instance_id),
                    model_provider = COALESCE(excluded.model_provider, runs.model_provider),
                    model_name = COALESCE(excluded.model_name, runs.model_name),
                    max_iterations = excluded.max_iterations,
                    min_eval_cases = excluded.min_eval_cases,
                    brief_excerpt = CASE WHEN excluded.brief_excerpt != '' THEN excluded.brief_excerpt ELSE runs.brief_excerpt END,
                    error = excluded.error,
                    updated_at = excluded.updated_at,
                    heartbeat_at = excluded.heartbeat_at
                """,
                (
                    run_id,
                    status,
                    worker_instance_id,
                    model_provider,
                    model_name,
                    max_iterations,
                    min_eval_cases,
                    brief_excerpt[:240],
                    error,
                    created_at or now,
                    now,
                    now,
                ),
            )

    def get_run(self, run_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
            return dict(row) if row else None

    def list_runs(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM runs ORDER BY created_at DESC").fetchall()
            return [dict(r) for r in rows]

    def reconcile_interrupted_runs(self, current_worker_id: str) -> List[str]:
        """Mark any prior-worker 'running' records as 'interrupted' on startup."""
        now = self._now_iso()
        msg = "Server restarted while run was in progress; resume from latest checkpoint."
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT run_id FROM runs
                WHERE status = 'running' AND (worker_instance_id IS NULL OR worker_instance_id != ?)
                """,
                (current_worker_id,),
            ).fetchall()
            orphaned_ids = [str(r["run_id"]) for r in rows]
            if orphaned_ids:
                conn.execute(
                    """
                    UPDATE runs
                    SET status = 'interrupted', error = ?, updated_at = ?, worker_instance_id = ?
                    WHERE status = 'running' AND (worker_instance_id IS NULL OR worker_instance_id != ?)
                    """,
                    (msg, now, current_worker_id, current_worker_id),
                )
            return orphaned_ids

    def record_draft(
        self,
        draft_id: str,
        brief: str,
        model_provider: str,
        model_name: str,
        expires_at: str,
        created_at: Optional[str] = None,
    ) -> None:
        now = self._now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO clarification_drafts (
                    draft_id, brief, model_provider, model_name, expires_at, consumed, created_at
                ) VALUES (?, ?, ?, ?, ?, 0, ?)
                """,
                (draft_id, brief, model_provider, model_name, expires_at, created_at or now),
            )

    def get_draft(self, draft_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM clarification_drafts WHERE draft_id = ?",
                (draft_id,),
            ).fetchone()
            return dict(row) if row else None

    def mark_draft_consumed(self, draft_id: str) -> bool:
        """Atomically consume an unconsumed draft; returns False if already consumed or missing."""
        now = self._now_iso()
        with self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE clarification_drafts
                SET consumed = 1, consumed_at = ?
                WHERE draft_id = ? AND consumed = 0
                """,
                (now, draft_id),
            )
            return cur.rowcount == 1

    def delete_draft(self, draft_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM clarification_drafts WHERE draft_id = ?", (draft_id,))

    def delete_expired_drafts(self, now_iso: Optional[str] = None) -> List[str]:
        now = now_iso or self._now_iso()
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT draft_id FROM clarification_drafts WHERE expires_at < ?",
                (now,),
            ).fetchall()
            expired = [str(r["draft_id"]) for r in rows]
            if expired:
                conn.execute("DELETE FROM clarification_drafts WHERE expires_at < ?", (now,))
            return expired

    def append_chat_message(
        self,
        run_id: str,
        sender: str,
        text: str,
        conversation_id: str = "default",
        citations: Optional[List[Dict[str, Any]]] = None,
        refusal: bool = False,
        refusal_reason: Optional[str] = None,
        latency_ms: float = 0.0,
        tools_called: Optional[List[Dict[str, Any]]] = None,
        grounded: bool = True,
    ) -> int:
        now = self._now_iso()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO chat_messages (
                    run_id, conversation_id, sender, text, citations_json,
                    refusal, refusal_reason, latency_ms, tools_called_json, grounded, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    conversation_id or "default",
                    sender,
                    text,
                    json.dumps(citations or []),
                    1 if refusal else 0,
                    refusal_reason,
                    float(latency_ms or 0.0),
                    json.dumps(tools_called or []),
                    1 if grounded else 0,
                    now,
                ),
            )
            return int(cur.lastrowid)

    def get_chat_history(
        self, run_id: str, conversation_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            if conversation_id:
                rows = conn.execute(
                    """
                    SELECT * FROM chat_messages
                    WHERE run_id = ? AND conversation_id = ?
                    ORDER BY id ASC
                    """,
                    (run_id, conversation_id),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT * FROM chat_messages
                    WHERE run_id = ?
                    ORDER BY id ASC
                    """,
                    (run_id,),
                ).fetchall()

        messages: List[Dict[str, Any]] = []
        for r in rows:
            item = dict(r)
            item["citations"] = json.loads(item.pop("citations_json", "[]") or "[]")
            item["tools_called"] = json.loads(item.pop("tools_called_json", "[]") or "[]")
            item["refusal"] = bool(item.get("refusal"))
            item["grounded"] = bool(item.get("grounded", 1))
            messages.append(item)
        return messages
