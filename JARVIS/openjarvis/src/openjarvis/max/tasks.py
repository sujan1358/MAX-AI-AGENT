"""8. Task Management Engine — PostgreSQL persistent queue, checkpoints, and discovery."""

from __future__ import annotations

import json
from typing import Any

from openjarvis.max.config import MaxConfig
from openjarvis.max.db import MaxDatabase
from openjarvis.max.research import ResearchEngine
from openjarvis.max.security import SecurityEngine


class TaskManagementEngine:
    """Manages persistent AI Kingdom tasks, priorities, crash recovery, and discovery."""

    def __init__(
        self,
        config: MaxConfig,
        db: MaxDatabase,
        security: SecurityEngine,
        research: ResearchEngine,
    ) -> None:
        self.config = config
        self.db = db
        self.security = security
        self.research = research

    def enqueue(
        self,
        title: str,
        description: str = "",
        *,
        source: str = "king",
        priority: int = 50,
        goal_id: int | None = None,
    ) -> int:
        """Insert a task into max.tasks (and mirror to public.tasks if present)."""
        tier = self.security.classify_action("code", f"{title} {description}").value
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                public_id = self._insert_public_task(cur, title, description)
                cur.execute(
                    f"""
                    INSERT INTO {self.db.schema}.tasks
                        (title, description, source, priority, status, risk_tier,
                         max_attempts, public_task_id, goal_id)
                    VALUES (%s, %s, %s, %s, 'queued', %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        title,
                        description,
                        source,
                        priority,
                        tier,
                        self.config.max_retries_per_step,
                        public_id,
                        goal_id,
                    ),
                )
                task_id = int(cur.fetchone()["id"])
        self.db.log_audit("tasks", "enqueue", task_id=task_id, target=title)
        return task_id

    def _insert_public_task(self, cur: Any, title: str, description: str) -> int | None:
        cur.execute("SELECT to_regclass('public.tasks') AS tbl")
        tbl = cur.fetchone()
        if not tbl or not tbl.get("tbl"):
            return None
        agent_id = self.db._ensure_public_agent(cur)
        cur.execute(
            """
            INSERT INTO public.tasks (title, description, assigned_agent_id, status)
            VALUES (%s, %s, %s, 'Pending')
            RETURNING id
            """,
            (title[:200], description, agent_id),
        )
        row = cur.fetchone()
        return int(row["id"]) if row else None

    def _sync_public_task_status(self, cur: Any, task_id: int, max_status: str) -> None:
        status_map = {
            "queued": "Pending",
            "planning": "In Progress",
            "in_progress": "In Progress",
            "testing": "In Progress",
            "debugging": "In Progress",
            "awaiting_approval": "Waiting Approval",
            "completed": "Done",
            "failed": "Failed",
            "blocked": "Failed",
        }
        pub_status = status_map.get(max_status, "In Progress")
        cur.execute(
            f"SELECT public_task_id FROM {self.db.schema}.tasks WHERE id = %s",
            (task_id,),
        )
        row = cur.fetchone()
        pub_id = row.get("public_task_id") if row else None
        if pub_id is not None:
            cur.execute(
                "UPDATE public.tasks SET status = %s WHERE id = %s",
                (pub_status, pub_id),
            )

    def set_task_cooldown(self, task_id: int, seconds: int) -> None:
        """Apply an exponential retry cooldown window so failed tasks do not spin."""
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    UPDATE {self.db.schema}.tasks
                    SET cooldown_until = NOW() + (%s * INTERVAL '1 second'),
                        updated_at = NOW()
                    WHERE id = %s
                    """,
                    (max(0, int(seconds)), task_id),
                )

    def claim_next(self) -> dict[str, Any] | None:
        """Atomically claim the highest-priority runnable task respecting cooldowns."""
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT * FROM {self.db.schema}.tasks
                    WHERE status IN ('queued', 'planning', 'in_progress', 'testing', 'debugging')
                      AND (cooldown_until IS NULL OR cooldown_until <= NOW())
                    ORDER BY
                        CASE WHEN status = 'queued' THEN 1 ELSE 0 END ASC,
                        priority DESC,
                        created_at ASC
                    FOR UPDATE SKIP LOCKED
                    LIMIT 1
                    """
                )
                row = cur.fetchone()
                if not row:
                    return None
                task_id = int(row["id"])
                cur.execute(
                    f"""
                    UPDATE {self.db.schema}.tasks
                    SET status = 'in_progress',
                        attempt_count = attempt_count + 1,
                        cooldown_until = NULL,
                        updated_at = NOW()
                    WHERE id = %s
                    RETURNING *
                    """,
                    (task_id,),
                )
                claimed = cur.fetchone()
                self._sync_public_task_status(cur, task_id, "in_progress")
                return dict(claimed) if claimed else None

    def get_task(self, task_id: int) -> dict[str, Any] | None:
        """Fetch a single task by ID."""
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT * FROM {self.db.schema}.tasks WHERE id = %s", (task_id,)
                )
                row = cur.fetchone()
                return dict(row) if row else None

    def get_steps(self, task_id: int) -> list[dict[str, Any]]:
        """Return ordered steps for a task."""
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT * FROM {self.db.schema}.task_steps
                    WHERE task_id = %s
                    ORDER BY step_index ASC
                    """,
                    (task_id,),
                )
                return [dict(r) for r in cur.fetchall()]

    def update_task_status(
        self,
        task_id: int,
        status: str,
        *,
        result_summary: str = "",
        last_error: str = "",
        branch_name: str | None = None,
        current_step: int | None = None,
    ) -> None:
        """Update task status, progress, and sync public.tasks."""
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                completed_clause = "NOW()" if status == "completed" else "completed_at"
                cur.execute(
                    f"""
                    UPDATE {self.db.schema}.tasks
                    SET status = %s,
                        result_summary = COALESCE(NULLIF(%s, ''), result_summary),
                        last_error = %s,
                        branch_name = COALESCE(%s, branch_name),
                        current_step = COALESCE(%s, current_step),
                        updated_at = NOW(),
                        completed_at = {completed_clause}
                    WHERE id = %s
                    """,
                    (
                        status,
                        result_summary,
                        last_error,
                        branch_name,
                        current_step,
                        task_id,
                    ),
                )
                self._sync_public_task_status(cur, task_id, status)

    def update_step_status(
        self,
        task_id: int,
        step_index: int,
        status: str,
        *,
        output_summary: str = "",
        error: str = "",
    ) -> None:
        """Update execution status of a single step."""
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                started = (
                    "COALESCE(started_at, NOW())"
                    if status == "in_progress"
                    else "started_at"
                )
                finished = (
                    "NOW()"
                    if status in {"done", "failed", "skipped"}
                    else "finished_at"
                )
                cur.execute(
                    f"""
                    UPDATE {self.db.schema}.task_steps
                    SET status = %s,
                        output_summary = %s,
                        error = %s,
                        started_at = {started},
                        finished_at = {finished}
                    WHERE task_id = %s AND step_index = %s
                    """,
                    (status, output_summary, error, task_id, step_index),
                )

    def save_checkpoint(
        self,
        task_id: int,
        phase: str,
        state: dict[str, Any],
        *,
        git_commit: str = "",
    ) -> int:
        """Persist a crash-recovery checkpoint to PostgreSQL."""
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    INSERT INTO {self.db.schema}.checkpoints
                        (task_id, phase, state_json, git_commit)
                    VALUES (%s, %s, %s::jsonb, %s)
                    RETURNING id
                    """,
                    (task_id, phase, json.dumps(state), git_commit),
                )
                return int(cur.fetchone()["id"])

    def latest_checkpoint(self, task_id: int) -> dict[str, Any] | None:
        """Retrieve the most recent recovery checkpoint for a task."""
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT * FROM {self.db.schema}.checkpoints
                    WHERE task_id = %s
                    ORDER BY created_at DESC, id DESC
                    LIMIT 1
                    """,
                    (task_id,),
                )
                row = cur.fetchone()
                return dict(row) if row else None

    def list_tasks(
        self, *, status: str | None = None, limit: int = 25
    ) -> list[dict[str, Any]]:
        """List tasks ordered by status priority and recency."""
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                if status:
                    cur.execute(
                        f"""
                        SELECT * FROM {self.db.schema}.tasks
                        WHERE status = %s
                        ORDER BY priority DESC, created_at DESC
                        LIMIT %s
                        """,
                        (status, limit),
                    )
                else:
                    cur.execute(
                        f"""
                        SELECT * FROM {self.db.schema}.tasks
                        ORDER BY created_at DESC
                        LIMIT %s
                        """,
                        (limit,),
                    )
                return [dict(r) for r in cur.fetchall()]

    def retry_task(self, task_id: int) -> dict[str, Any]:
        """Reset a failed or blocked task (and its failed steps) back to queued."""
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    UPDATE {self.db.schema}.tasks
                    SET status = 'queued',
                        last_error = '',
                        updated_at = NOW()
                    WHERE id = %s
                    RETURNING *
                    """,
                    (task_id,),
                )
                row = cur.fetchone()
                if not row:
                    raise ValueError(f"Task #{task_id} not found")
                cur.execute(
                    f"""
                    UPDATE {self.db.schema}.task_steps
                    SET status = 'pending', error = ''
                    WHERE task_id = %s AND status = 'failed'
                    """,
                    (task_id,),
                )
                self._sync_public_task_status(cur, task_id, "queued")
        self.db.log_audit("tasks", "retry_task", task_id=task_id)
        return dict(row)

    def delete_task(self, task_id: int) -> bool:
        """Delete a task from max.tasks and its mirrored public.tasks row."""
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"DELETE FROM {self.db.schema}.tasks WHERE id = %s RETURNING public_task_id",
                    (task_id,),
                )
                row = cur.fetchone()
                if not row:
                    return False
                pub_id = row.get("public_task_id")
                if pub_id is not None:
                    cur.execute("DELETE FROM public.tasks WHERE id = %s", (pub_id,))
        self.db.log_audit("tasks", "delete_task", target=str(task_id))
        return True

    def discover_opportunities(self, *, enqueue_new: bool = True) -> dict[str, Any]:
        """Analyse AI Kingdom and optionally enqueue newly discovered tasks (deduplicated)."""
        analysis = self.research.analyse_architecture(save_snapshot=True)
        findings = analysis["findings"]
        existing_titles: set[str] = set()
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT title FROM {self.db.schema}.tasks
                    WHERE status NOT IN ('failed', 'blocked')
                    """
                )
                existing_titles = {r["title"] for r in cur.fetchall()}

        prio_map = {"high": 80, "medium": 50, "low": 20}
        created_ids: list[int] = []
        if enqueue_new:
            for item in findings:
                title = item["title"]
                if title in existing_titles:
                    continue
                tid = self.enqueue(
                    title,
                    item.get("description", ""),
                    source="discovery",
                    priority=prio_map.get(item.get("priority", "medium"), 50),
                )
                created_ids.append(tid)
                existing_titles.add(title)

        return {
            "summary": analysis["summary"],
            "findings_count": len(findings),
            "enqueued_task_ids": created_ids,
            "findings": findings,
        }
