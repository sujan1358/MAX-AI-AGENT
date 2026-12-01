"""Autonomous Recovery Engine — detects interrupted tasks and recovers from checkpoints."""

from __future__ import annotations

import json
from typing import Any

from openjarvis.max.db import MaxDatabase
from openjarvis.max.debugging import DebuggingEngine
from openjarvis.max.security import RiskTier, SecurityEngine
from openjarvis.max.tasks import TaskManagementEngine


class AutonomousRecoveryEngine:
    """Recovers interrupted tasks, enforces cooldowns & bounded retries, and tracks loop state."""

    def __init__(
        self,
        db: MaxDatabase,
        security: SecurityEngine,
        tasks: TaskManagementEngine,
        debugging: DebuggingEngine,
    ) -> None:
        self.db = db
        self.security = security
        self.tasks = tasks
        self.debugging = debugging

    def get_loop_state(self) -> dict[str, Any]:
        """Fetch persistent continuous-loop controller state from PostgreSQL."""
        try:
            with self.db.connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        f"SELECT * FROM {self.db.schema}.loop_state WHERE id = 1"
                    )
                    row = cur.fetchone()
                    if row:
                        return dict(row)
        except Exception:
            pass
        return {
            "id": 1,
            "desired_state": "stopped",
            "actual_state": "idle",
            "cycle_count": 0,
            "consecutive_failures": 0,
            "last_error": "",
        }

    def update_loop_state(
        self,
        *,
        desired_state: str | None = None,
        actual_state: str | None = None,
        increment_cycles: bool = False,
        consecutive_failures: int | None = None,
        last_error: str | None = None,
        last_summary: dict[str, Any] | None = None,
        heartbeat: bool = True,
    ) -> dict[str, Any]:
        """Update continuous development loop state safely in PostgreSQL."""
        try:
            with self.db.connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        f"""
                        INSERT INTO {self.db.schema}.loop_state (id) VALUES (1)
                        ON CONFLICT (id) DO NOTHING
                        """
                    )
                    cur.execute(
                        f"""
                        UPDATE {self.db.schema}.loop_state
                        SET desired_state = COALESCE(%s, desired_state),
                            actual_state = COALESCE(%s, actual_state),
                            cycle_count = cycle_count + %s,
                            consecutive_failures = COALESCE(%s, consecutive_failures),
                            last_error = COALESCE(%s, last_error),
                            last_summary_json = COALESCE(%s::jsonb, last_summary_json),
                            last_heartbeat_at = CASE WHEN %s THEN NOW() ELSE last_heartbeat_at END,
                            updated_at = NOW()
                        WHERE id = 1
                        RETURNING *
                        """,
                        (
                            desired_state,
                            actual_state,
                            1 if increment_cycles else 0,
                            consecutive_failures,
                            last_error,
                            json.dumps(last_summary, default=str) if last_summary is not None else None,
                            heartbeat,
                        ),
                    )
                    row = cur.fetchone()
                    return dict(row) if row else {}
        except Exception:
            return self.get_loop_state()

    def scan_recoverable_tasks(self) -> dict[str, Any]:
        """Inspect PostgreSQL for interrupted or cooldown-ready retryable failed tasks."""
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT id, title, status, attempt_count, max_attempts, last_error, cooldown_until
                    FROM {self.db.schema}.tasks
                    WHERE status IN ('in_progress', 'planning', 'testing', 'debugging', 'failed')
                      AND (cooldown_until IS NULL OR cooldown_until <= NOW())
                    ORDER BY updated_at ASC
                    """
                )
                rows = [dict(r) for r in cur.fetchall()]

        interrupted = [r for r in rows if r["status"] != "failed"]
        retryable = [
            r
            for r in rows
            if r["status"] == "failed" and int(r["attempt_count"]) < int(r["max_attempts"])
        ]
        exhausted = [
            r
            for r in rows
            if r["status"] == "failed" and int(r["attempt_count"]) >= int(r["max_attempts"])
        ]
        return {
            "interrupted": interrupted,
            "retryable_failed": retryable,
            "exhausted_unrecoverable": exhausted,
        }

    def recover_interrupted(self, *, use_llm: bool = False) -> dict[str, Any]:
        """Re-queue interrupted or retryable tasks cleanly without duplicating work."""
        scan = self.scan_recoverable_tasks()
        recovered_ids: list[int] = []

        for item in scan["interrupted"]:
            tid = int(item["id"])
            ckpt = self.tasks.latest_checkpoint(tid)
            self.tasks.update_task_status(tid, "queued")
            recovered_ids.append(tid)
            self.db.log_audit(
                "recovery",
                "resume_interrupted",
                task_id=tid,
                details={"checkpoint_phase": ckpt["phase"] if ckpt else "none"},
            )

        for item in scan["retryable_failed"]:
            tid = int(item["id"])
            if item.get("last_error"):
                self.debugging.diagnose(str(item["last_error"]), task_id=tid, use_llm=use_llm)
            self.tasks.retry_task(tid)
            recovered_ids.append(tid)

        return {
            "recovered_task_ids": recovered_ids,
            "exhausted_unrecoverable": scan["exhausted_unrecoverable"],
        }

    def request_git_rollback(self, task_id: int, target_commit: str, reason: str) -> int:
        """Never perform destructive Git reset without explicit KING approval."""
        return self.security.request_approval(
            task_id=task_id,
            action_type="irreversible_operation",
            description=f"Git rollback for task #{task_id} to commit {target_commit}: {reason}",
            payload={"task_id": task_id, "target_commit": target_commit},
            risk_tier=RiskTier.HIGH,
        )
