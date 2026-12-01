"""2. Planning Engine — decomposes tasks into persisted, risk-classified steps."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from openjarvis.max.db import MaxDatabase
from openjarvis.max.memory import MemoryEngine
from openjarvis.max.reasoning import ReasoningEngine
from openjarvis.max.security import RiskTier, SecurityEngine


@dataclass(slots=True)
class PlannedStep:
    """A single executable step in a MAX task plan."""

    step_index: int
    title: str
    action_type: str
    risk_tier: str
    payload: dict[str, Any] = field(default_factory=dict)
    assigned_role: str = "Developer"
    depends_on: list[int] = field(default_factory=list)
    acceptance_check: str = ""
    complexity: str = "medium"


class PlanningEngine:
    """Creates, validates, replans, and persists dependency-aware development plans."""

    def __init__(
        self,
        db: MaxDatabase,
        security: SecurityEngine,
        memory: MemoryEngine,
        reasoning: ReasoningEngine,
    ) -> None:
        self.db = db
        self.security = security
        self.memory = memory
        self.reasoning = reasoning

    @staticmethod
    def _infer_role(action_type: str, title: str) -> str:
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

    def create_plan(
        self,
        task_id: int,
        title: str,
        description: str,
        *,
        use_llm: bool = True,
    ) -> list[PlannedStep]:
        """Generate a dependency-aware, role-assigned plan and persist it in PostgreSQL."""
        steps: list[PlannedStep] = []
        if use_llm:
            ctx = json.dumps(self.memory.recall_context(title, limit=4), default=str)
            data = self.reasoning.reason_json(
                (
                    f"Create a concise 3-to-5 step development plan for AI Kingdom task:\n"
                    f"Title: {title}\nDescription: {description}\n"
                    'JSON schema: {"steps": [{"title": str, "action_type": "research|code|test|review|doc|commit", '
                    '"target": str, "depends_on": [int], "acceptance_check": str, "complexity": "low|medium|high"}]}'
                ),
                context_summary=ctx[:2500],
                role="Architect",
                task_id=task_id,
            )
            if data and isinstance(data.get("steps"), list):
                for idx, item in enumerate(data["steps"][:8]):
                    if not isinstance(item, dict):
                        continue
                    s_title = str(item.get("title", f"Step {idx + 1}")).strip()
                    action_type = str(item.get("action_type", "code")).strip()
                    target = str(item.get("target", ""))
                    tier = self.security.classify_action(
                        action_type, f"{s_title} {target}"
                    )
                    deps = [
                        int(d)
                        for d in (item.get("depends_on") or [])
                        if isinstance(d, int) and 0 <= d < idx
                    ]
                    if not deps and idx > 0:
                        deps = [idx - 1]
                    role = self._infer_role(action_type, s_title)
                    steps.append(
                        PlannedStep(
                            step_index=idx,
                            title=s_title,
                            action_type=action_type,
                            risk_tier=tier.value,
                            payload={"target": target},
                            assigned_role=role,
                            depends_on=deps,
                            acceptance_check=str(item.get("acceptance_check", ""))[:200],
                            complexity=str(item.get("complexity", "medium")),
                        )
                    )

        if not steps:
            steps = self._deterministic_plan(title, description)

        self._save_steps(task_id, steps)
        return steps

    def replan_remaining_steps(
        self,
        task_id: int,
        title: str,
        failed_step_index: int,
        error_summary: str,
        *,
        use_llm: bool = True,
    ) -> list[PlannedStep]:
        """Revise remaining pending/failed steps cleanly without discarding done steps."""
        replacement: list[PlannedStep] = [
            PlannedStep(
                step_index=failed_step_index,
                title=f"Heal & re-apply fix for: {title}",
                action_type="code",
                risk_tier=self.security.classify_action("code", title).value,
                payload={"replan_reason": error_summary[:250]},
                assigned_role="Developer",
                depends_on=[],
                acceptance_check="Syntax check and pytest pass",
                complexity="medium",
            ),
            PlannedStep(
                step_index=failed_step_index + 1,
                title="Re-run verification tests & independent review",
                action_type="test",
                risk_tier=RiskTier.ROUTINE.value,
                assigned_role="Tester",
                depends_on=[failed_step_index],
                acceptance_check="pytest green + review approved",
                complexity="low",
            ),
        ]
        if use_llm:
            data = self.reasoning.reason_json(
                (
                    f"Task #{task_id} ({title}) failed at step {failed_step_index} with:\n"
                    f"{error_summary[:1000]}\n"
                    "Propose a 2-to-3 step recovery sub-plan.\n"
                    'JSON schema: {"steps": [{"title": str, "action_type": "code|test|review|doc", "target": str}]}'
                ),
                role="Architect",
                task_id=task_id,
            )
            if data and isinstance(data.get("steps"), list) and data["steps"]:
                parsed: list[PlannedStep] = []
                for offset, item in enumerate(data["steps"][:4]):
                    if not isinstance(item, dict):
                        continue
                    idx = failed_step_index + offset
                    s_title = str(item.get("title", f"Recovery step {offset + 1}")).strip()
                    act = str(item.get("action_type", "code")).strip()
                    tgt = str(item.get("target", ""))
                    parsed.append(
                        PlannedStep(
                            step_index=idx,
                            title=s_title,
                            action_type=act,
                            risk_tier=self.security.classify_action(act, f"{s_title} {tgt}").value,
                            payload={"target": tgt, "replanned": True},
                            assigned_role=self._infer_role(act, s_title),
                            depends_on=[idx - 1] if offset > 0 else [],
                            acceptance_check="Verify recovery step cleanly",
                        )
                    )
                if parsed:
                    replacement = parsed

        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    DELETE FROM {self.db.schema}.task_steps
                    WHERE task_id = %s AND step_index >= %s
                    """,
                    (task_id, failed_step_index),
                )
                for step in replacement:
                    cur.execute(
                        f"""
                        INSERT INTO {self.db.schema}.task_steps
                            (task_id, step_index, title, action_type, risk_tier, status,
                             payload_json, assigned_role, depends_on_json, acceptance_check, complexity)
                        VALUES (%s, %s, %s, %s, %s, 'pending', %s::jsonb, %s, %s::jsonb, %s, %s)
                        """,
                        (
                            task_id,
                            step.step_index,
                            step.title,
                            step.action_type,
                            step.risk_tier,
                            json.dumps(step.payload),
                            step.assigned_role,
                            json.dumps(step.depends_on),
                            step.acceptance_check,
                            step.complexity,
                        ),
                    )
        return replacement

    def _deterministic_plan(self, title: str, description: str) -> list[PlannedStep]:
        """Fallback deterministic engineering plan when offline or LLM returns invalid JSON."""
        combined = f"{title} {description}"
        tier = self.security.classify_action("code", combined)
        return [
            PlannedStep(
                0,
                f"Inspect relevant AI Kingdom files for: {title}",
                "research",
                RiskTier.ROUTINE.value,
                assigned_role="Research",
                depends_on=[],
                acceptance_check="Index and locate target modules",
                complexity="low",
            ),
            PlannedStep(
                1,
                f"Implement changes for: {title}",
                "code",
                tier.value,
                assigned_role="Developer",
                depends_on=[0],
                acceptance_check="Clean diff inside workspace jail",
                complexity="medium",
            ),
            PlannedStep(
                2,
                "Run automated tests and syntax/lint checks",
                "test",
                RiskTier.ROUTINE.value,
                assigned_role="Tester",
                depends_on=[1],
                acceptance_check="pytest and compileall pass",
                complexity="low",
            ),
            PlannedStep(
                3,
                "Update documentation & record Git checkpoint",
                "commit",
                RiskTier.ROUTINE.value,
                assigned_role="Documentation",
                depends_on=[2],
                acceptance_check="Docs synced and local Git checkpoint saved",
                complexity="low",
            ),
        ]

    def _save_steps(self, task_id: int, steps: list[PlannedStep]) -> None:
        with self.db.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"DELETE FROM {self.db.schema}.task_steps WHERE task_id = %s",
                    (task_id,),
                )
                for step in steps:
                    cur.execute(
                        f"""
                        INSERT INTO {self.db.schema}.task_steps
                            (task_id, step_index, title, action_type, risk_tier, status,
                             payload_json, assigned_role, depends_on_json, acceptance_check, complexity)
                        VALUES (%s, %s, %s, %s, %s, 'pending', %s::jsonb, %s, %s::jsonb, %s, %s)
                        """,
                        (
                            task_id,
                            step.step_index,
                            step.title,
                            step.action_type,
                            step.risk_tier,
                            json.dumps(step.payload),
                            step.assigned_role,
                            json.dumps(step.depends_on),
                            step.acceptance_check,
                            step.complexity,
                        ),
                    )
                cur.execute(
                    f"""
                    UPDATE {self.db.schema}.tasks
                    SET status = 'planning', current_step = 0, updated_at = NOW()
                    WHERE id = %s
                    """,
                    (task_id,),
                )
