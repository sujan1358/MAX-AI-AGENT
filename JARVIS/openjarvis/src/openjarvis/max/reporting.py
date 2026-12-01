"""10. Reporting Engine — status briefs and reports for the KING."""

from __future__ import annotations

from typing import Any

from openjarvis.max.config import MaxConfig
from openjarvis.max.db import MaxDatabase
from openjarvis.max.security import SecurityEngine
from openjarvis.max.tasks import TaskManagementEngine


class ReportingEngine:
    """Produces concise progress, approval, and architecture reports for the KING."""

    def __init__(
        self,
        config: MaxConfig,
        db: MaxDatabase,
        security: SecurityEngine,
        tasks: TaskManagementEngine,
    ) -> None:
        self.config = config
        self.db = db
        self.security = security
        self.tasks = tasks

    def build_king_report(self) -> dict[str, Any]:
        """Compile a full status report for the KING from PostgreSQL."""
        pending_approvals = self.security.list_approvals("pending")
        all_tasks = self.tasks.list_tasks(limit=50)

        counts: dict[str, int] = {}
        for t in all_tasks:
            st = t["status"]
            counts[st] = counts.get(st, 0) + 1

        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT summary, git_commit, created_at
                    FROM {self.db.schema}.architecture_snapshots
                    ORDER BY created_at DESC
                    LIMIT 1
                    """
                )
                arch = cur.fetchone()
                cur.execute(
                    f"""
                    SELECT engine_name, action, target, outcome, created_at
                    FROM {self.db.schema}.audit_logs
                    ORDER BY created_at DESC
                    LIMIT 10
                    """
                )
                recent_logs = [dict(r) for r in cur.fetchall()]

        return {
            "agent": {
                "name": self.config.agent_name,
                "character": self.config.character,
                "role": self.config.role,
                "autonomy_level": self.config.autonomy_level,
                "project_root": str(self.config.project_root),
            },
            "task_counts": counts,
            "recent_tasks": [
                {
                    "id": t["id"],
                    "title": t["title"],
                    "status": t["status"],
                    "priority": t["priority"],
                    "branch": t["branch_name"],
                }
                for t in all_tasks[:10]
            ],
            "pending_approvals": pending_approvals,
            "latest_architecture": dict(arch) if arch else None,
            "recent_audit": recent_logs,
        }

    def format_text_report(self) -> str:
        """Render a readable report string for CLI/chat display."""
        report = self.build_king_report()
        lines = [
            f"=== {report['agent']['name']} ({report['agent']['character']}) — Report to the KING ===",
            f"Scope: {report['agent']['project_root']} | Autonomy Target: Level {report['agent']['autonomy_level']}",
            f"Task Summary: {report['task_counts'] or 'No tasks yet'}",
        ]
        if report["latest_architecture"]:
            lines.append(f"Architecture: {report['latest_architecture']['summary']}")
        if report["pending_approvals"]:
            lines.append(
                f"Pending KING Approvals ({len(report['pending_approvals'])}):"
            )
            for ap in report["pending_approvals"]:
                lines.append(
                    f"  - [#{ap['id']}] ({ap['risk_tier']}) {ap['action_type']}: {ap['description']}"
                )
        else:
            lines.append("Pending KING Approvals: 0")

        if report["recent_tasks"]:
            lines.append("Recent Tasks:")
            for t in report["recent_tasks"][:5]:
                lines.append(f"  - [#{t['id']}] [{t['status']}] {t['title']}")
        return "\n".join(lines)
