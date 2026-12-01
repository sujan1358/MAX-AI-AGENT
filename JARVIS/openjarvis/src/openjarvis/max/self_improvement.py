"""Self-Improvement Engine — analyses task outcomes and proposes MAX upgrades."""

from __future__ import annotations

from typing import Any

from openjarvis.max.db import MaxDatabase
from openjarvis.max.security import RiskTier, SecurityEngine


class SelfImprovementEngine:
    """Analyses past tasks, failure patterns, and strategies without auto-modifying core code."""

    def __init__(self, db: MaxDatabase, security: SecurityEngine) -> None:
        self.db = db
        self.security = security

    def analyse_performance(self) -> dict[str, Any]:
        """Compute task success metrics, recurring failures, and review trends."""
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT status, COUNT(*) AS cnt
                    FROM {self.db.schema}.tasks
                    GROUP BY status
                    """
                )
                task_counts = {r["status"]: int(r["cnt"]) for r in cur.fetchall()}

                cur.execute(
                    f"""
                    SELECT error_signature, error_message, times_seen, verified
                    FROM {self.db.schema}.errors_and_solutions
                    ORDER BY times_seen DESC, updated_at DESC
                    LIMIT 5
                    """
                )
                recurring_errors = [dict(r) for r in cur.fetchall()]

                cur.execute(
                    f"""
                    SELECT agent_role, status, COUNT(*) AS cnt,
                           COALESCE(AVG(duration_ms), 0)::INTEGER AS avg_ms
                    FROM {self.db.schema}.agent_runs
                    GROUP BY agent_role, status
                    ORDER BY agent_role
                    """
                )
                agent_stats = [dict(r) for r in cur.fetchall()]

                cur.execute(
                    f"""
                    SELECT verdict, COUNT(*) AS cnt
                    FROM {self.db.schema}.code_reviews
                    GROUP BY verdict
                    """
                )
                review_counts = {r["verdict"]: int(r["cnt"]) for r in cur.fetchall()}

        total = sum(task_counts.values())
        completed = task_counts.get("completed", 0)
        failed = task_counts.get("failed", 0)
        success_rate = round((completed / total) * 100.0, 1) if total else 100.0

        recommendations: list[str] = []
        if failed > 0 or recurring_errors:
            recommendations.append(
                "Prioritize resolving recurring error signatures and add regression tests before retrying."
            )
        if review_counts.get("rejected", 0) > 0:
            recommendations.append(
                "Strengthen pre-commit syntax/test checks to reduce rejected code reviews."
            )
        if not recommendations:
            recommendations.append(
                "Execution quality is healthy; continue proactive discovery and test coverage."
            )

        return {
            "total_tasks": total,
            "task_counts": task_counts,
            "success_rate_pct": success_rate,
            "recurring_errors": recurring_errors,
            "agent_stats": agent_stats,
            "review_counts": review_counts,
            "recommendations": recommendations,
        }

    def generate_proposals(self, *, request_king_approval: bool = False) -> dict[str, Any]:
        """Generate and store improvement proposals in PostgreSQL (never self-applies)."""
        analysis = self.analyse_performance()
        created_ids: list[int] = []
        approval_ids: list[int] = []

        with self.db.connection() as conn:
            with conn.cursor() as cur:
                for rec in analysis["recommendations"]:
                    title = rec[:90]
                    cur.execute(
                        f"""
                        SELECT id FROM {self.db.schema}.improvement_proposals
                        WHERE title = %s AND status = 'proposed'
                        LIMIT 1
                        """,
                        (title,),
                    )
                    if cur.fetchone():
                        continue
                    cur.execute(
                        f"""
                        INSERT INTO {self.db.schema}.improvement_proposals
                            (category, title, analysis, proposal, requires_king_approval, status)
                        VALUES ('strategy', %s, %s, %s, TRUE, 'proposed')
                        RETURNING id
                        """,
                        (
                            title,
                            f"Success rate {analysis['success_rate_pct']}% across {analysis['total_tasks']} tasks.",
                            rec,
                        ),
                    )
                    pid = int(cur.fetchone()["id"])
                    created_ids.append(pid)

        if request_king_approval and created_ids:
            aid = self.security.request_approval(
                task_id=None,
                action_type="self_modification",
                description=(
                    f"Review {len(created_ids)} MAX self-improvement proposal(s): "
                    + "; ".join(analysis["recommendations"][:2])
                ),
                payload={"proposal_ids": created_ids},
                risk_tier=RiskTier.HIGH,
            )
            approval_ids.append(aid)

        self.db.log_audit(
            "self_improvement",
            "generate_proposals",
            target=f"{len(created_ids)} proposals",
            details={"approval_ids": approval_ids},
        )
        return {
            "analysis": analysis,
            "created_proposal_ids": created_ids,
            "approval_ids": approval_ids,
        }

    def list_proposals(self, limit: int = 20) -> list[dict[str, Any]]:
        """List recorded improvement proposals."""
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    SELECT * FROM {self.db.schema}.improvement_proposals
                    ORDER BY created_at DESC
                    LIMIT %s
                    """,
                    (limit,),
                )
                return [dict(r) for r in cur.fetchall()]
