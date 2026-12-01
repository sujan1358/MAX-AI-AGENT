"""PostgreSQL repository helper for the AI Kingdom backend."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

import psycopg
from psycopg.rows import dict_row

from AIKingdom.config import Settings, load_settings
from AIKingdom.simulation import (
    STARTER_NPCS,
    generate_ai_npc_reply,
    generate_npc_reply,
    next_world_values,
)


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

    def search_memories(
        self, query: str, agent_id: int = 1, limit: int = 25
    ) -> list[dict[str, Any]]:
        pattern = f"%{query.strip()}%"
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, agent_id, content, created_at
                    FROM public.memories
                    WHERE agent_id = %s AND content ILIKE %s
                    ORDER BY created_at DESC, id DESC
                    LIMIT %s;
                    """,
                    (agent_id, pattern, limit),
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

    def ensure_game_schema(self) -> None:
        """Idempotently create AI Kingdom game world & NPC tables."""
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS public.world_state (
                        id INTEGER PRIMARY KEY DEFAULT 1,
                        kingdom_name TEXT NOT NULL DEFAULT 'AI Kingdom',
                        day INTEGER NOT NULL DEFAULT 1,
                        time_of_day TEXT NOT NULL DEFAULT 'Morning',
                        prosperity INTEGER NOT NULL DEFAULT 50,
                        treasury INTEGER NOT NULL DEFAULT 1000,
                        alert_level TEXT NOT NULL DEFAULT 'Peaceful',
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    );
                    INSERT INTO public.world_state (id) VALUES (1)
                    ON CONFLICT (id) DO NOTHING;

                    CREATE TABLE IF NOT EXISTS public.npcs (
                        id SERIAL PRIMARY KEY,
                        name TEXT NOT NULL UNIQUE,
                        role TEXT NOT NULL,
                        mood TEXT NOT NULL DEFAULT 'Neutral',
                        location TEXT NOT NULL DEFAULT 'Town Square',
                        status TEXT NOT NULL DEFAULT 'Active',
                        notes TEXT NOT NULL DEFAULT '',
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    );
                    """
                )

    def get_world_state(self) -> dict[str, Any]:
        self.ensure_game_schema()
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM public.world_state WHERE id = 1;")
                return dict(cur.fetchone())

    def update_world_state(
        self,
        *,
        kingdom_name: str | None = None,
        day: int | None = None,
        time_of_day: str | None = None,
        prosperity: int | None = None,
        treasury: int | None = None,
        alert_level: str | None = None,
    ) -> dict[str, Any]:
        self.ensure_game_schema()
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE public.world_state
                    SET kingdom_name = COALESCE(%s, kingdom_name),
                        day = COALESCE(%s, day),
                        time_of_day = COALESCE(%s, time_of_day),
                        prosperity = COALESCE(%s, prosperity),
                        treasury = COALESCE(%s, treasury),
                        alert_level = COALESCE(%s, alert_level),
                        updated_at = NOW()
                    WHERE id = 1
                    RETURNING *;
                    """,
                    (kingdom_name, day, time_of_day, prosperity, treasury, alert_level),
                )
                return dict(cur.fetchone())

    def list_npcs(self, limit: int = 100) -> list[dict[str, Any]]:
        self.ensure_game_schema()
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT * FROM public.npcs ORDER BY id ASC LIMIT %s;",
                    (limit,),
                )
                return [dict(r) for r in cur.fetchall()]

    def upsert_npc(
        self,
        *,
        name: str,
        role: str,
        mood: str = "Neutral",
        location: str = "Town Square",
        status: str = "Active",
        notes: str = "",
    ) -> dict[str, Any]:
        self.ensure_game_schema()
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO public.npcs (name, role, mood, location, status, notes)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (name)
                    DO UPDATE SET
                        role = EXCLUDED.role,
                        mood = EXCLUDED.mood,
                        location = EXCLUDED.location,
                        status = EXCLUDED.status,
                        notes = EXCLUDED.notes,
                        updated_at = NOW()
                    RETURNING *;
                    """,
                    (name, role, mood, location, status, notes),
                )
                return dict(cur.fetchone())

    def update_npc(
        self,
        npc_id: int,
        *,
        mood: str | None = None,
        location: str | None = None,
        status: str | None = None,
        notes: str | None = None,
    ) -> dict[str, Any] | None:
        self.ensure_game_schema()
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE public.npcs
                    SET mood = COALESCE(%s, mood),
                        location = COALESCE(%s, location),
                        status = COALESCE(%s, status),
                        notes = COALESCE(%s, notes),
                        updated_at = NOW()
                    WHERE id = %s
                    RETURNING *;
                    """,
                    (mood, location, status, notes, npc_id),
                )
                row = cur.fetchone()
                return dict(row) if row else None

    def seed_starter_npcs(self) -> list[dict[str, Any]]:
        """Idempotently populate starter AI Kingdom NPCs."""
        return [self.upsert_npc(**npc) for npc in STARTER_NPCS]

    def advance_world_tick(self) -> dict[str, Any]:
        """Advance kingdom time of day, update prosperity/treasury, and log activity."""
        current = self.get_world_state()
        npcs = self.list_npcs()
        active_npcs = sum(1 for n in npcs if n.get("status") == "Active")
        tasks = self.list_tasks(limit=200)
        done_tasks = sum(1 for t in tasks if t.get("status") == "Done")
        nxt = next_world_values(current, active_npcs, done_tasks)
        updated = self.update_world_state(**nxt)
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM public.agents WHERE name = 'MAX' LIMIT 1;")
                ag = cur.fetchone()
                if ag:
                    cur.execute(
                        "INSERT INTO public.activity_logs (agent_id, action, details) VALUES (%s, %s, %s);",
                        (
                            ag["id"],
                            f"World tick -> Day {updated['day']} ({updated['time_of_day']})",
                            f"prosperity={updated['prosperity']}, treasury={updated['treasury']}",
                        ),
                    )
        return updated

    def interact_with_npc(
        self, npc_id: int, message: str, *, use_ai: bool = False
    ) -> dict[str, Any] | None:
        """Interact with an NPC, returning reply and recording conversation if agent exists."""
        self.ensure_game_schema()
        with self.connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM public.npcs WHERE id = %s;", (npc_id,))
                row = cur.fetchone()
        if not row:
            return None
        npc = dict(row)
        world = self.get_world_state()
        if use_ai:
            reply, source = generate_ai_npc_reply(npc, world, message)
        else:
            reply, source = generate_npc_reply(npc, world, message), "rule"
        self.add_conversation("King", f"[To {npc['name']}] {message}")
        self.add_conversation("Agent", reply)
        return {"npc": npc, "world": world, "reply": reply, "source": source}
