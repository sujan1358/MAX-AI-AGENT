"""MAX Core Agent — single Level 4 Autonomous AI Developer for AI Kingdom."""

from __future__ import annotations

import json
import logging
import re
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
from openjarvis.max.dependencies import DependencyIntelligenceEngine
from openjarvis.max.documentation import DocumentationEngine
from openjarvis.max.memory import MemoryEngine
from openjarvis.max.orchestration import MultiAgentOrchestrator
from openjarvis.max.performance import PerformanceOptimizationEngine
from openjarvis.max.planning import PlanningEngine
from openjarvis.max.reasoning import ReasoningEngine
from openjarvis.max.recovery import AutonomousRecoveryEngine
from openjarvis.max.reporting import ReportingEngine
from openjarvis.max.research import ResearchEngine
from openjarvis.max.review import CodeReviewEngine
from openjarvis.max.security import (
    ApprovalRequiredError,
    RiskTier,
    SecurityEngine,
    SecurityViolation,
)
from openjarvis.max.self_improvement import SelfImprovementEngine
from openjarvis.max.tasks import TaskManagementEngine
from openjarvis.max.testing import TestingEngine
from openjarvis.max.vision import ProjectVisionEngine
from openjarvis.max.vision_ui import VisualInteractionEngine
from openjarvis.max.voice import VoiceCommandEngine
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
            db=self.db,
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

        # Initialize Stage 2 autonomous expansion engines
        self.performance = PerformanceOptimizationEngine(self.max_config, self.db)
        self.orchestrator = MultiAgentOrchestrator(self.db)
        self.vision = ProjectVisionEngine(self.max_config, self.db, self.research)
        self.dependencies = DependencyIntelligenceEngine(
            self.max_config, self.db, self.security
        )
        self.review = CodeReviewEngine(
            self.max_config, self.db, self.security, self.reasoning
        )
        self.recovery = AutonomousRecoveryEngine(
            self.db, self.security, self.tasks, self.debugging
        )
        self.documentation = DocumentationEngine(
            self.max_config, self.db, self.memory
        )
        self.self_improvement = SelfImprovementEngine(self.db, self.security)
        self.visual_ui = VisualInteractionEngine(
            self.max_config, self.db, self.security
        )
        self.voice = VoiceCommandEngine(self.max_config, self.db, self.security)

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

    def _brain_select_next_task(
        self,
        *,
        discover_if_empty: bool = True,
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        """Strategic Brain selector balancing hardware headroom, recovery, and project vision."""
        try:
            metrics = self.performance.collect_metrics(save_to_db=True)
            if float(metrics.get("ram_percent", 0.0)) >= self.max_config.max_ram_percent:
                self.db.log_audit(
                    "brain",
                    "throttle_ram",
                    outcome="paused",
                    details=metrics,
                )
                return None, {"throttled": True, "metrics": metrics}
        except Exception:
            pass

        try:
            self.recovery.recover_interrupted(use_llm=False)
        except Exception:
            pass

        task = self.tasks.claim_next()
        discovery: dict[str, Any] | None = None
        if task is None and discover_if_empty:
            discovery = self.tasks.discover_opportunities(enqueue_new=True)
            task = self.tasks.claim_next()
        return task, discovery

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
            task, info = self._brain_select_next_task(
                discover_if_empty=discover_if_empty
            )
            if task is None:
                self.db.set_agent_status("Idle")
                if info and info.get("throttled"):
                    return {"status": "throttled", **info}
                if info is not None:
                    return {"status": "idle", "discovery": info}
                return {"status": "idle"}

            return self.execute_task(int(task["id"]), use_llm=use_llm)
        except Exception as exc:
            self.db.set_agent_status("Error")
            raise exc

    def run_unified_cycle(
        self,
        *,
        discover_if_empty: bool = True,
        use_llm: bool = True,
    ) -> dict[str, Any]:
        """Execute MAX's 15-step unified autonomous engineering lifecycle."""
        metrics = self.performance.collect_metrics(save_to_db=True)
        recovery = self.recovery.recover_interrupted(use_llm=use_llm)
        goals = self.vision.seed_default_goals()
        vision_check = self.vision.check_consistency()
        cycle_outcome = self.run_autonomous_cycle(
            discover_if_empty=discover_if_empty,
            use_llm=use_llm,
        )
        doc_sync = self.documentation.check_documentation_sync()
        improvement = self.self_improvement.analyse_performance()
        report = self.reporting.build_king_report()
        return {
            "hardware_metrics": metrics,
            "recovery": recovery,
            "vision_goals": len(goals),
            "vision_consistency": vision_check,
            "execution": cycle_outcome,
            "documentation_sync": doc_sync,
            "self_improvement": improvement,
            "king_report": report,
        }

    def run_loop(
        self,
        *,
        interval_seconds: float = 30.0,
        max_cycles: int | None = None,
        discover_if_empty: bool = True,
        use_llm: bool = True,
        stop_on_approval: bool = True,
        unified: bool = False,
    ) -> list[dict[str, Any]]:
        """Run MAX continuously with DB control state, failure circuit breaker, and safe pauses."""
        outcomes: list[dict[str, Any]] = []
        cycles = 0
        consecutive_failures = 0
        self.recovery.update_loop_state(
            desired_state="running",
            actual_state="working",
            consecutive_failures=0,
        )
        try:
            while max_cycles is None or cycles < max_cycles:
                state = self.recovery.get_loop_state()
                if state.get("desired_state") in ("paused", "stopped") and cycles > 0:
                    break

                cycles += 1
                if unified:
                    uni = self.run_unified_cycle(
                        discover_if_empty=discover_if_empty,
                        use_llm=use_llm,
                    )
                    outcome = uni.get("execution", uni)
                else:
                    outcome = self.run_autonomous_cycle(
                        discover_if_empty=discover_if_empty,
                        use_llm=use_llm,
                    )
                outcomes.append(outcome)
                status = outcome.get("status")

                if status in ("failed", "blocked"):
                    consecutive_failures += 1
                elif status in ("completed", "idle"):
                    consecutive_failures = 0

                if consecutive_failures >= self.max_config.loop_failure_limit:
                    self.recovery.update_loop_state(
                        desired_state="paused",
                        actual_state="circuit_breaker",
                        increment_cycles=True,
                        consecutive_failures=consecutive_failures,
                        last_error=str(outcome.get("error", "Repeated failures")),
                        last_summary=outcome,
                    )
                    break

                self.recovery.update_loop_state(
                    actual_state="idle" if status == "idle" else "working",
                    increment_cycles=True,
                    consecutive_failures=consecutive_failures,
                    last_error=str(outcome.get("error", "")),
                    last_summary=outcome,
                )

                if status == "awaiting_approval" and stop_on_approval:
                    break
                if max_cycles is not None and cycles >= max_cycles:
                    break
                if status in ("idle", "throttled"):
                    time.sleep(max(0.1, interval_seconds))
        except KeyboardInterrupt:
            self.db.set_agent_status("Idle")
            self.recovery.update_loop_state(desired_state="stopped", actual_state="idle")
        else:
            self.recovery.update_loop_state(actual_state="idle")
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

        conflicts = self.orchestrator.detect_file_conflicts(steps)
        if conflicts:
            self.db.log_audit(
                "orchestration",
                "conflict_detected",
                task_id=task_id,
                outcome="warning",
                details={"conflicts": conflicts},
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
                role = self.orchestrator.route_step_role(
                    step["action_type"], step["title"]
                )
                role_outcome = self.orchestrator.delegate(
                    task_id=task_id,
                    role=role,
                    step_title=step["title"],
                    fn=lambda s=step: self._execute_step(
                        task_id, task, s, use_llm=use_llm
                    ),
                )
                output = role_outcome.summary
                self.tasks.update_step_status(
                    task_id, idx, "done", output_summary=output
                )
                self.tasks.save_checkpoint(
                    task_id,
                    f"step_{idx}_done",
                    {"step_index": idx, "role": role, "output": output[:500]},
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
                healed_out, heal_diag = self._attempt_self_heal(
                    task_id, task, step, str(err), use_llm=use_llm
                )
                if healed_out is not None:
                    self.tasks.update_step_status(
                        task_id, idx, "done", output_summary=healed_out
                    )
                    self.tasks.save_checkpoint(
                        task_id,
                        f"step_{idx}_self_healed",
                        {"step_index": idx, "output": healed_out[:500]},
                        git_commit=self.coding.current_commit(),
                    )
                    continue

                self.tasks.update_step_status(task_id, idx, "failed", error=str(err))
                self.tasks.update_task_status(task_id, "failed", last_error=str(err))
                try:
                    self.tasks.set_task_cooldown(task_id, 60)
                    self.memory.record_episode(
                        task_id=task_id,
                        title=task["title"],
                        outcome="failed",
                        lesson_summary=f"Step '{step['title']}' failed: {str(err)[:350]} | Diagnosis: {heal_diag.get('root_cause', '')}",
                        importance_score=1.4,
                    )
                except Exception:
                    pass
                self.db.set_agent_status("Error")
                return {
                    "status": "failed",
                    "task_id": task_id,
                    "error": str(err),
                    "diagnosis": heal_diag,
                }

        review_res: dict[str, Any] | None = None
        try:
            review_outcome = self.orchestrator.delegate(
                task_id=task_id,
                role="IndependentCodeReviewer",
                step_title="Independent pre-completion review",
                fn=lambda: json.dumps(
                    self.review.review_changes(task_id=task_id, use_llm=use_llm)
                ),
            )
            review_res = json.loads(review_outcome.summary)
        except Exception:
            review_res = None

        if review_res and review_res.get("verdict") == "rejected":
            reason = f"Independent code review rejected changes: {review_res.get('findings')}"
            self.tasks.update_task_status(task_id, "failed", last_error=reason)
            try:
                self.tasks.set_task_cooldown(task_id, 60)
                self.memory.record_episode(
                    task_id=task_id,
                    title=task["title"],
                    outcome="rejected_review",
                    lesson_summary=reason[:500],
                    importance_score=1.3,
                )
            except Exception:
                pass
            self.db.set_agent_status("Error")
            return {
                "status": "failed",
                "task_id": task_id,
                "error": reason,
                "review": review_res,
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
        try:
            self.memory.record_episode(
                task_id=task_id,
                title=task["title"],
                outcome="completed",
                lesson_summary=f"Completed {len(steps)} step(s) on branch {branch or 'main'}.",
            )
        except Exception:
            pass
        self.db.set_agent_status("Idle")
        return {
            "status": "completed",
            "task_id": task_id,
            "branch": branch,
            "summary": summary,
            "review": review_res,
        }

    def _attempt_self_heal(
        self,
        task_id: int,
        task: dict[str, Any],
        step: dict[str, Any],
        error_text: str,
        *,
        use_llm: bool,
    ) -> tuple[str | None, dict[str, Any]]:
        """Attempt bounded iterative diagnosis -> patch -> re-verify self-healing."""
        last_diag: dict[str, Any] = {}
        current_err = error_text
        for attempt in range(1, max(1, self.max_config.max_heal_attempts) + 1):
            ctx_parts: list[str] = []
            for cand in re.findall(r"[A-Za-z0-9_./\\-]+\.(?:py|cpp|h|ini|md)", f"{current_err} {task.get('title', '')}"):
                norm = cand.replace("\\", "/").lstrip("./")
                try:
                    snippet = self.coding.read_file(norm, start_line=1, end_line=80)
                    ctx_parts.append(f"=== {norm} ===\n{snippet}")
                    if len("\n".join(ctx_parts)) >= 1800:
                        break
                except Exception:
                    continue
            repair = self.debugging.propose_repair_action(
                task_id=task_id,
                step_title=f"{step['title']} (heal attempt {attempt})",
                error_text=current_err,
                context_snippet="\n\n".join(ctx_parts),
                use_llm=use_llm,
            )
            last_diag = repair
            if repair.get("action") in ("write", "patch") and repair.get("path"):
                try:
                    applied_note = self._apply_code_action(task_id, repair)
                    re_out = self._execute_step(task_id, task, step, use_llm=use_llm)
                    self.debugging.mark_solution_verified(
                        repair["signature"],
                        f"Self-healed attempt {attempt}: {applied_note}",
                    )
                    return f"Self-healed ({applied_note}) -> {re_out}", last_diag
                except ApprovalRequiredError:
                    raise
                except Exception as retry_err:
                    current_err = str(retry_err)
                    continue
            else:
                break
        return None, last_diag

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
        if action_type == "review":
            res = self.review.review_changes(task_id=task_id, use_llm=use_llm)
            if res.get("verdict") == "rejected":
                raise RuntimeError(f"Code review rejected: {res.get('findings')}")
            return json.dumps(res)
        if action_type == "doc":
            res = self.documentation.check_documentation_sync()
            return json.dumps(res)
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
            step_role = str(step.get("assigned_role") or self.orchestrator.route_step_role(action_type, step["title"]))
            proposal = self.reasoning.reason_json(
                (
                    f"Implement step: {step['title']}\n"
                    f"Task: {task['title']} — {task.get('description', '')}\n"
                    'Return JSON: {"actions": [{"action": "write|patch|noop", "path": "relative/path", "content": "...", "target": "...", "replacement": "...", "note": "..."}]}'
                ),
                context_summary=context_snippet,
                role=step_role,
                task_id=task_id,
            )
            if proposal:
                items = proposal.get("actions")
                if not isinstance(items, list):
                    items = [proposal]
                notes = [
                    self._apply_code_action(task_id, item)
                    for item in items
                    if isinstance(item, dict)
                ]
                applied = [n for n in notes if n]
                if applied:
                    return "; ".join(applied)
        return f"Executed step '{step['title']}' cleanly."

    def _apply_code_action(self, task_id: int, item: dict[str, Any]) -> str:
        """Apply a single write or patch code proposal inside the workspace jail."""
        action = str(item.get("action", "noop")).lower()
        path = item.get("path")
        if not path or action == "noop":
            return ""
        if action == "write":
            rel = self.coding.write_file(
                path, str(item.get("content", "")), task_id=task_id
            )
            return f"Wrote {rel}: {item.get('note', '')}"
        if action == "patch":
            rel = self.coding.apply_patch(
                path,
                str(item.get("target", "")),
                str(item.get("replacement", "")),
                task_id=task_id,
            )
            return f"Patched {rel}: {item.get('note', '')}"
        return ""
