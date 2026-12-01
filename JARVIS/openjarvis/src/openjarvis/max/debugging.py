"""6. Debugging Engine — error signature extraction, solution recall, and root-cause analysis."""

from __future__ import annotations

import hashlib
import re
from typing import Any

from openjarvis.max.db import MaxDatabase
from openjarvis.max.memory import MemoryEngine
from openjarvis.max.reasoning import ReasoningEngine
from openjarvis.max.security import SecurityEngine

_FILE_LINE_RE = re.compile(r'File "([^"]+)", line (\d+)')


def _error_signature(error_text: str) -> str:
    """Compute a stable short hash signature from the tail of an error/traceback."""
    lines = [ln.strip() for ln in error_text.strip().splitlines() if ln.strip()]
    tail = "\n".join(lines[-3:]) if lines else "unknown"
    normalized = re.sub(r"line \d+", "line N", tail)
    return hashlib.sha256(normalized.encode("utf-8", errors="ignore")).hexdigest()[:16]


class DebuggingEngine:
    """Analyses failures, checks PostgreSQL history for known fixes, and guides recovery."""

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

    def diagnose(
        self,
        error_text: str,
        *,
        task_id: int | None = None,
        context_summary: str = "",
        use_llm: bool = True,
    ) -> dict[str, Any]:
        """Diagnose an error using stored PostgreSQL solutions first, then LLM analysis."""
        safe_error = self.security.sanitize_text(error_text)
        sig = _error_signature(safe_error)
        file_match = _FILE_LINE_RE.search(safe_error)
        file_path = file_match.group(1) if file_match else ""

        known = self.memory.find_known_solution(sig)
        if known:
            self.db.log_audit(
                "debugging", "matched_known_solution", task_id=task_id, target=sig
            )
            return {
                "signature": sig,
                "from_memory": True,
                "file_path": known.get("file_path", file_path),
                "root_cause": known.get("root_cause", ""),
                "solution": known.get("solution", ""),
            }

        root_cause = ""
        solution = ""
        if use_llm:
            data = self.reasoning.reason_json(
                (
                    "Diagnose this AI Kingdom error and suggest a minimal fix.\n"
                    f"Error:\n{safe_error[:2000]}\n\n"
                    'JSON schema: {"root_cause": str, "solution": str}'
                ),
                context_summary=context_summary[:2000],
                task_id=task_id,
            )
            if data:
                root_cause = str(data.get("root_cause", ""))
                solution = str(data.get("solution", ""))

        self.memory.record_error_solution(
            sig,
            safe_error[:2000],
            file_path=file_path,
            root_cause=root_cause,
            solution=solution,
            verified=False,
        )
        self.db.log_audit("debugging", "diagnosed_error", task_id=task_id, target=sig)
        return {
            "signature": sig,
            "from_memory": False,
            "file_path": file_path,
            "root_cause": root_cause,
            "solution": solution,
        }

    def propose_repair_action(
        self,
        *,
        task_id: int | None,
        step_title: str,
        error_text: str,
        context_snippet: str = "",
        use_llm: bool = True,
    ) -> dict[str, Any]:
        """Diagnose a failure and produce a structured patch/write repair action if possible."""
        diag = self.diagnose(
            error_text,
            task_id=task_id,
            context_summary=context_snippet,
            use_llm=use_llm,
        )
        repair: dict[str, Any] = {
            "signature": diag["signature"],
            "root_cause": diag.get("root_cause", ""),
            "solution": diag.get("solution", ""),
            "action": "noop",
        }
        if not use_llm:
            return repair

        safe_err = self.security.sanitize_text(error_text)[:2000]
        proposal = self.reasoning.reason_json(
            (
                f"Self-heal failed step '{step_title}'.\n"
                f"Diagnosis: {repair['root_cause']} | Solution hint: {repair['solution']}\n"
                f"Failure details:\n{safe_err}\n\n"
                "Rules: For action='patch', 'target' MUST be one or more complete, verbatim lines copied from the file context so replacing 'target' with 'replacement' yields valid syntax. "
                "Prefer action='patch' for small fixes or action='write' with complete valid file contents in 'content'.\n"
                'JSON schema: {"action": "patch|write|noop", "path": "relative/path", "target": str, "replacement": str, "content": str, "note": str}'
            ),
            context_summary=context_snippet[:2000],
            role="Developer",
            task_id=task_id,
        )
        if proposal and isinstance(proposal, dict):
            repair.update(proposal)
        return repair

    def mark_solution_verified(self, signature: str, solution: str) -> None:
        """Mark a fix as verified in PostgreSQL after tests pass."""
        self.memory.record_error_solution(
            signature,
            "",
            solution=solution,
            verified=True,
        )
