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


class PlanningEngine:
    """Creates, validates, and persists structured development plans."""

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

    def create_plan(
        self,
        task_id: int,
        title: str,
        description: str,
        *,
        use_llm: bool = True,
    ) -> list[PlannedStep]:
        """Generate a risk-classified development plan and store steps in PostgreSQL."""
        steps: list[PlannedStep] = []
        if use_llm:
            ctx = json.dumps(self.memory.recall_context(title, limit=4), default=str)
            data = self.reasoning.reason_json(
                (
                    f"Create a concise 3-to-5 step development plan for AI Kingdom task:\n"
                    f"Title: {title}\nDescription: {description}\n"
                    'JSON schema: {"steps": [{"title": str, "action_type": "research|code|test|doc|commit", "target": str}]}'
                ),
                context_summary=ctx[:2500],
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
                    steps.append(
                        PlannedStep(
                            step_index=idx,
                            title=s_title,
                            action_type=action_type,
                            risk_tier=tier.value,
                            payload={"target": target},
                        )
                    )

        if not steps:
            steps = self._deterministic_plan(title, description)

        self._save_steps(task_id, steps)
        return steps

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
            ),
            PlannedStep(1, f"Implement changes for: {title}", "code", tier.value),
            PlannedStep(
                2,
                "Run automated tests and syntax/lint checks",
                "test",
                RiskTier.ROUTINE.value,
            ),
            PlannedStep(
                3,
                "Update documentation & record Git checkpoint",
                "commit",
                RiskTier.ROUTINE.value,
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
                            (task_id, step_index, title, action_type, risk_tier, status, payload_json)
                        VALUES (%s, %s, %s, %s, %s, 'pending', %s::jsonb)
                        """,
                        (
                            task_id,
                            step.step_index,
                            step.title,
                            step.action_type,
                            step.risk_tier,
                            json.dumps(step.payload),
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
