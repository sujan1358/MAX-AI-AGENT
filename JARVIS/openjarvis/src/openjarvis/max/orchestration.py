"""Multi-Agent Orchestration Engine — coordinates 7 specialized roles inside MAX."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable

from openjarvis.max.db import MaxDatabase

SPECIALIZED_ROLES = (
    "Architect",
    "Research",
    "Developer",
    "Tester",
    "SecurityAuditor",
    "IndependentCodeReviewer",
    "Documentation",
)


@dataclass(slots=True)
class RoleOutcome:
    """Result from delegating work to one specialized internal role."""

    role: str
    step_title: str
    status: str
    duration_ms: int
    summary: str


class MultiAgentOrchestrator:
    """Coordinates 7 specialized internal roles while MAX remains primary coordinator."""

    def __init__(self, db: MaxDatabase) -> None:
        self.db = db

    def route_step_role(self, action_type: str, title: str = "") -> str:
        """Select the best specialized role for a task step."""
        lower = f"{action_type} {title}".lower()
        if action_type == "research":
            return "Research"
        if action_type == "test":
            return "Tester"
        if action_type == "review" or "review" in lower:
            return "IndependentCodeReviewer"
        if action_type == "doc" or "doc" in lower or "readme" in lower:
            return "Documentation"
        if any(k in lower for k in ("security", "auth", "secret", "audit")):
            return "SecurityAuditor"
        if any(k in lower for k in ("architect", "design", "vision", "plan")):
            return "Architect"
        return "Developer"

    def detect_file_conflicts(self, steps: list[dict[str, Any]]) -> list[str]:
        """Detect steps targeting the same relative path to avoid conflicting edits."""
        seen: dict[str, int] = {}
        conflicts: list[str] = []
        for s in steps:
            payload = s.get("payload_json") or {}
            target = str(payload.get("target") or "").strip()
            if not target:
                continue
            idx = int(s.get("step_index", 0))
            if target in seen:
                conflicts.append(
                    f"Target '{target}' referenced by steps {seen[target]} and {idx}"
                )
            else:
                seen[target] = idx
        return conflicts

    def delegate(
        self,
        *,
        task_id: int | None,
        role: str,
        step_title: str,
        fn: Callable[[], str],
    ) -> RoleOutcome:
        """Run a specialized role handler, measure latency, and record in max.agent_runs."""
        if role not in SPECIALIZED_ROLES:
            raise ValueError(f"Unknown specialized role: {role!r}")
        t0 = time.monotonic()
        status = "completed"
        try:
            summary = fn()
        except Exception as exc:
            status = "failed"
            summary = str(exc)
            raise
        finally:
            elapsed_ms = int((time.monotonic() - t0) * 1000)
            self._record_run(task_id, role, step_title, status, elapsed_ms, summary)
        return RoleOutcome(
            role=role,
            step_title=step_title,
            status=status,
            duration_ms=elapsed_ms,
            summary=summary,
        )

    def _record_run(
        self,
        task_id: int | None,
        role: str,
        step_title: str,
        status: str,
        duration_ms: int,
        summary: str,
    ) -> None:
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    INSERT INTO {self.db.schema}.agent_runs
                        (task_id, agent_role, step_title, status, duration_ms, output_summary)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (task_id, role, step_title, status, duration_ms, summary[:1000]),
                )
