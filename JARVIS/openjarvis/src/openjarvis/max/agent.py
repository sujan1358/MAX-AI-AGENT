"""MAX Core Agent — single Level 4 Autonomous AI Developer for AI Kingdom."""

from __future__ import annotations

import json
import logging
import time
from typing import Any, List, Optional

from openjarvis.agents._stubs import AgentContext, AgentResult, ToolUsingAgent
from openjarvis.core.events import EventBus
from openjarvis.core.registry import AgentRegistry
from openjarvis.core.types import ToolResult
from openjarvis.engine._stubs import InferenceEngine
from openjarvis.max.coding import CodingEngine
from openjarvis.max.config import MaxConfig, load_max_config
from openjarvis.max.db import MaxDatabase
from openjarvis.max.debugging import DebuggingEngine
from openjarvis.max.memory import MemoryEngine
from openjarvis.max.planning import PlanningEngine
from openjarvis.max.reasoning import ReasoningEngine
from openjarvis.max.reporting import ReportingEngine
from openjarvis.max.research import ResearchEngine
from openjarvis.max.security import (
    ApprovalRequiredError,
    RiskTier,
    SecurityEngine,
    SecurityViolation,
)
from openjarvis.max.tasks import TaskManagementEngine
from openjarvis.max.testing import TestingEngine
from openjarvis.tools._stubs import BaseTool

logger = logging.getLogger(__name__)


@AgentRegistry.register("max")
class MaxAgent(ToolUsingAgent):
    """Single autonomous AI developer agent composed of 10 internal engines."""

    agent_id = "max"
    accepts_tools = True
    _default_temperature = 0.2
    _default_max_tokens = 2048
    _default_max_turns = 20

    def __init__(
        self,
        engine: InferenceEngine | None = None,
        model: str | None = None,
        *,
        tools: Optional[List[BaseTool]] = None,
        bus: Optional[EventBus] = None,
        max_config: MaxConfig | None = None,
        db: MaxDatabase | None = None,
        ensure_db: bool = True,
        **kwargs: Any,
    ) -> None:
        self.max_config = max_config or load_max_config()
        self.db = db or MaxDatabase(self.max_config)
        if ensure_db:
            try:
                self.db.ensure_schema()
            except Exception as exc:
                logger.warning("MAX PostgreSQL schema initialization skipped: %s", exc)

        # Initialize the 10 internal engines of this single agent
        self.security = SecurityEngine(self.max_config, self.db)
        self.memory = MemoryEngine(self.db, self.security)
        self.reasoning = ReasoningEngine(
            self.max_config,
            self.security,
            engine=engine,
            model=model,
        )
        self.research = ResearchEngine(
            self.max_config, self.db, self.security, self.memory
        )
        self.planning = PlanningEngine(
            self.db, self.security, self.memory, self.reasoning
        )
        self.coding = CodingEngine(self.max_config, self.db, self.security)
        self.testing = TestingEngine(self.max_config, self.db, self.security)
        self.debugging = DebuggingEngine(
            self.db, self.security, self.memory, self.reasoning
        )
        self.tasks = TaskManagementEngine(
            self.max_config, self.db, self.security, self.research
        )
        self.reporting = ReportingEngine(
            self.max_config, self.db, self.security, self.tasks
        )

        resolved_engine, resolved_model = self._safe_resolve_engine(engine, model)
        super().__init__(
            resolved_engine,
            resolved_model,
            tools=tools,
            bus=bus,
            temperature=kwargs.pop("temperature", self._default_temperature),
            max_tokens=kwargs.pop("max_tokens", self._default_max_tokens),
            max_turns=kwargs.pop("max_turns", self._default_max_turns),
            **kwargs,
        )

    def _safe_resolve_engine(
        self,
        engine: InferenceEngine | None,
        model: str | None,
    ) -> tuple[Any, str]:
        if engine is not None:
            return engine, model or self.max_config.model
        try:
            return self.reasoning.resolve_engine()
        except Exception:
            return None, model or self.max_config.model

    def run(
        self,
        input: str,
        context: Optional[AgentContext] = None,
        **kwargs: Any,
    ) -> AgentResult:
        """Respond to a direct command or question from the KING."""
        self._emit_turn_start(input)
        try:
            self.db.set_agent_status("Thinking")
            self.memory.log_conversation("King", input)
        except Exception:
            pass

        recalled: dict[str, Any] = {}
        try:
            recalled = self.memory.recall_context(input, limit=6)
        except Exception:
            pass

        ctx_summary = json.dumps(recalled, default=str)[:3000] if recalled else ""
        try:
            answer = self.reasoning.reason(input, context_summary=ctx_summary)
            self.db.set_agent_status("Idle")
            self.memory.log_conversation("Agent", answer)
            self._emit_turn_end(output=answer)
            return AgentResult(content=answer, turns=1, metadata={"agent": "max"})
        except Exception as exc:
            try:
                self.db.set_agent_status("Error")
            except Exception:
                pass
            msg = f"MAX could not complete reasoning call: {exc}"
            self._emit_turn_end(error=msg)
            return AgentResult(
                content=msg,
                tool_results=[
                    ToolResult(call_id="max", output=str(exc), error=str(exc))
                ],
                turns=1,
                metadata={"agent": "max", "error": str(exc)},
            )

    def run_autonomous_cycle(
        self,
        *,
        discover_if_empty: bool = True,
        use_llm: bool = True,
    ) -> dict[str, Any]:
        """Claim and execute the next persistent task with checkpointing & recovery."""
        self.db.ensure_schema()
        self.db.set_agent_status("Working")
        try:
            task = self.tasks.claim_next()
            if task is None and discover_if_empty:
                discovery = self.tasks.discover_opportunities(enqueue_new=True)
                task = self.tasks.claim_next()
                if task is None:
                    self.db.set_agent_status("Idle")
                    return {"status": "idle", "discovery": discovery}
            if task is None:
                self.db.set_agent_status("Idle")
                return {"status": "idle"}

            return self.execute_task(int(task["id"]), use_llm=use_llm)
        except Exception as exc:
            self.db.set_agent_status("Error")
            raise exc

    def run_loop(
        self,
        *,
        interval_seconds: float = 30.0,
        max_cycles: int | None = None,
        discover_if_empty: bool = True,
        use_llm: bool = True,
        stop_on_approval: bool = True,
    ) -> list[dict[str, Any]]:
        """Run MAX continuously (or for *max_cycles*) with safe approval pauses."""
        outcomes: list[dict[str, Any]] = []
        cycles = 0
        try:
            while max_cycles is None or cycles < max_cycles:
                cycles += 1
                outcome = self.run_autonomous_cycle(
                    discover_if_empty=discover_if_empty,
                    use_llm=use_llm,
                )
                outcomes.append(outcome)
                status = outcome.get("status")
                if status == "awaiting_approval" and stop_on_approval:
                    break
                if max_cycles is not None and cycles >= max_cycles:
                    break
                if status == "idle":
                    time.sleep(max(0.1, interval_seconds))
        except KeyboardInterrupt:
            self.db.set_agent_status("Idle")
        return outcomes

    def execute_task(self, task_id: int, *, use_llm: bool = True) -> dict[str, Any]:
        """Execute a single queued or interrupted task from PostgreSQL checkpoints."""
        task = self.tasks.get_task(task_id)
        if not task:
            raise ValueError(f"Task #{task_id} not found")

        self.db.set_agent_status("Working")
        branch = self.coding.ensure_task_branch(task_id)
        if branch:
            self.tasks.update_task_status(task_id, "in_progress", branch_name=branch)

        steps = self.tasks.get_steps(task_id)
        if not steps:
            self.planning.create_plan(
                task_id,
                task["title"],
                task.get("description", ""),
                use_llm=use_llm,
            )
            steps = self.tasks.get_steps(task_id)
            self.tasks.save_checkpoint(
                task_id,
                "planned",
                {"step_count": len(steps), "branch": branch},
                git_commit=self.coding.current_commit(),
            )

        for step in steps:
            idx = int(step["step_index"])
            if step["status"] == "done":
                continue

            if step["risk_tier"] == RiskTier.HIGH.value:
                approval_id = self.security.request_approval(
                    task_id=task_id,
                    action_type="major_architecture_change",
                    description=f"Step {idx + 1} of task #{task_id} ({task['title']}): {step['title']}",
                    payload=step.get("payload_json") or {},
                    risk_tier=RiskTier.HIGH,
                )
                self.db.set_agent_status("Idle")
                return {
                    "status": "awaiting_approval",
                    "task_id": task_id,
                    "approval_id": approval_id,
                    "step_index": idx,
                }

            self.tasks.update_step_status(task_id, idx, "in_progress")
            self.tasks.update_task_status(task_id, "in_progress", current_step=idx)

            try:
                output = self._execute_step(task_id, task, step, use_llm=use_llm)
                self.tasks.update_step_status(
                    task_id, idx, "done", output_summary=output
                )
                self.tasks.save_checkpoint(
                    task_id,
                    f"step_{idx}_done",
                    {"step_index": idx, "output": output[:500]},
                    git_commit=self.coding.current_commit(),
                )
            except ApprovalRequiredError as ap_err:
                self.tasks.update_step_status(
                    task_id, idx, "pending", error=str(ap_err)
                )
                self.db.set_agent_status("Idle")
                return {
                    "status": "awaiting_approval",
                    "task_id": task_id,
                    "approval_id": ap_err.approval_id,
                }
            except SecurityViolation as sec_err:
                self.tasks.update_step_status(
                    task_id, idx, "failed", error=str(sec_err)
                )
                self.tasks.update_task_status(
                    task_id, "blocked", last_error=str(sec_err)
                )
                self.db.set_agent_status("Error")
                return {"status": "blocked", "task_id": task_id, "error": str(sec_err)}
            except Exception as err:
                diag = self.debugging.diagnose(
                    str(err), task_id=task_id, use_llm=use_llm
                )
                self.tasks.update_step_status(task_id, idx, "failed", error=str(err))
                self.tasks.update_task_status(task_id, "failed", last_error=str(err))
                self.db.set_agent_status("Error")
                return {
                    "status": "failed",
                    "task_id": task_id,
                    "error": str(err),
                    "diagnosis": diag,
                }

        summary = f"Completed task #{task_id}: {task['title']}"
        self.tasks.update_task_status(task_id, "completed", result_summary=summary)
        self.memory.remember_fact(
            "history",
            f"task:{task_id}",
            summary,
            source_task_id=task_id,
            mirror_public=True,
        )
        self.db.set_agent_status("Idle")
        return {
            "status": "completed",
            "task_id": task_id,
            "branch": branch,
            "summary": summary,
        }

    def _execute_step(
        self,
        task_id: int,
        task: dict[str, Any],
        step: dict[str, Any],
        *,
        use_llm: bool,
    ) -> str:
        action_type = step["action_type"]
        if action_type == "research":
            stats = self.research.index_codebase()
            matches = self.research.search_index(task["title"].split()[0], limit=5)
            return f"Indexed {stats['total_files']} files; matched {len(matches)} relevant files."
        if action_type == "test":
            self.tasks.update_task_status(task_id, "testing")
            syntax = self.testing.run_syntax_check(task_id=task_id)
            tests = self.testing.run_python_tests(task_id=task_id)
            if not syntax.passed or not tests.passed:
                raise RuntimeError(
                    f"Checks failed:\n{syntax.stderr}\n{tests.stdout}\n{tests.stderr}"
                )
            return f"Syntax & tests passed ({tests.stdout.strip() or 'ok'})."
        if action_type == "commit":
            ckpt = self.coding.git_checkpoint(
                f"max(task-{task_id}): {task['title']}",
                task_id=task_id,
            )
            return json.dumps(ckpt)

        # code / doc step
        if use_llm:
            keyword = task["title"].split()[0] if task.get("title") else ""
            matches = self.research.search_index(keyword, limit=5) if keyword else []
            context_snippet = json.dumps(matches, default=str)[:2000]
            proposal = self.reasoning.reason_json(
                (
                    f"Implement step: {step['title']}\n"
                    f"Task: {task['title']} — {task.get('description', '')}\n"
                    'Return JSON: {"action": "write|noop", "path": "relative/path", "content": "...", "note": "..."}'
                ),
                context_summary=context_snippet,
            )
            if proposal and proposal.get("action") == "write" and proposal.get("path"):
                rel = self.coding.write_file(
                    proposal["path"],
                    str(proposal.get("content", "")),
                    task_id=task_id,
                )
                return f"Updated {rel}: {proposal.get('note', '')}"
        return f"Executed step '{step['title']}' cleanly."
