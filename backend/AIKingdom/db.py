"""PostgreSQL repository helper for the AI Kingdom backend."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

import psycopg
from psycopg.rows import dict_row

from AIKingdom.config import Settings, load_settings


class KingdomDatabase:
    """Thin PostgreSQL repository over AI Kingdom's public tables."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or load_settings()

    @contextmanager
    def connection(self) -> Iterator[Any]:
        conn = psycopg.connect(
            self.settings.dsn, row_factory=dict_row, connect_timeout=5
        )
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def ping(self) -> str:
        """Return PostgreSQL server version string."""
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT version() AS version;")
                return str(cur.fetchone()["version"])

    def list_agents(self) -> list[dict[str, Any]]:
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id, name, role, status, created_at FROM public.agents ORDER BY id;")
                return [dict(r) for r in cur.fetchall()]

    def list_tasks(self, limit: int = 50) -> list[dict[str, Any]]:
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, title, description, assigned_agent_id, status, created_at
                    FROM public.tasks
                    ORDER BY created_at DESC, id DESC
                    LIMIT %s;
                    """,
                    (limit,),
                )
                return [dict(r) for r in cur.fetchall()]

    def create_task(
        self, title: str, description: str = "", assigned_agent_id: int = 1
    ) -> dict[str, Any]:
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO public.tasks (title, description, assigned_agent_id, status)
                    VALUES (%s, %s, %s, 'Pending')
                    RETURNING id, title, description, assigned_agent_id, status, created_at;
                    """,
                    (title[:200], description, assigned_agent_id),
                )
                return dict(cur.fetchone())

    def update_task_status(self, task_id: int, status: str) -> dict[str, Any] | None:
        allowed = {"Pending", "In Progress", "Waiting Approval", "Done", "Failed"}
        if status not in allowed:
            raise ValueError(f"Invalid task status: {status}")
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE public.tasks
                    SET status = %s
                    WHERE id = %s
                    RETURNING id, title, description, assigned_agent_id, status, created_at;
                    """,
                    (status, task_id),
                )
                row = cur.fetchone()
                return dict(row) if row else None

    def get_stats(self) -> dict[str, int]:
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) AS c FROM public.agents;")
                agents_count = int(cur.fetchone()["c"])
                cur.execute("SELECT COUNT(*) AS c FROM public.tasks;")
                tasks_count = int(cur.fetchone()["c"])
                cur.execute("SELECT COUNT(*) AS c FROM public.memories;")
                memories_count = int(cur.fetchone()["c"])
                cur.execute("SELECT COUNT(*) AS c FROM public.conversations;")
                convs_count = int(cur.fetchone()["c"])
                return {
                    "agents": agents_count,
                    "tasks": tasks_count,
                    "memories": memories_count,
                    "conversations": convs_count,
                }

    def list_memories(self, agent_id: int = 1, limit: int = 50) -> list[dict[str, Any]]:
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, agent_id, content, created_at
                    FROM public.memories
                    WHERE agent_id = %s
                    ORDER BY created_at DESC, id DESC
                    LIMIT %s;
                    """,
                    (agent_id, limit),
                )
                return [dict(r) for r in cur.fetchall()]

    def add_memory(self, content: str, agent_id: int = 1) -> dict[str, Any]:
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO public.memories (agent_id, content)
                    VALUES (%s, %s)
                    RETURNING id, agent_id, content, created_at;
                    """,
                    (agent_id, content),
                )
                return dict(cur.fetchone())

    def list_conversations(self, agent_id: int = 1, limit: int = 50) -> list[dict[str, Any]]:
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, agent_id, speaker, message, created_at
                    FROM public.conversations
                    WHERE agent_id = %s
                    ORDER BY created_at DESC, id DESC
                    LIMIT %s;
                    """,
                    (agent_id, limit),
                )
                return [dict(r) for r in cur.fetchall()]

    def add_conversation(
        self, speaker: str, message: str, agent_id: int = 1
    ) -> dict[str, Any]:
        normalized = "King" if speaker.lower() in {"king", "user"} else "Agent"
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO public.conversations (agent_id, speaker, message)
                    VALUES (%s, %s, %s)
                    RETURNING id, agent_id, speaker, message, created_at;
                    """,
                    (agent_id, normalized, message),
                )
                return dict(cur.fetchone())

    def list_activity(self, limit: int = 50) -> list[dict[str, Any]]:
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, agent_id, action, details, created_at
                    FROM public.activity_logs
                    ORDER BY created_at DESC, id DESC
                    LIMIT %s;
                    """,
                    (limit,),
                )
                return [dict(r) for r in cur.fetchall()]
