"""1. Reasoning Engine — local-first LLM interface for MAX."""

from __future__ import annotations

import json
import re
import time
from typing import Any

from openjarvis.core.types import Message, Role
from openjarvis.engine._stubs import InferenceEngine
from openjarvis.max.config import MaxConfig
from openjarvis.max.db import MaxDatabase
from openjarvis.max.security import SecurityEngine

MAX_IDENTITY_PROMPT = """You are MAX, the dedicated Level 4 Autonomous AI Developer for the AI Kingdom project.
Character: Labrador Retriever — loyal, persistent, thorough, honest, and reports directly to the KING.
Scope: You work EXCLUSIVELY on the AI Kingdom codebase ({project_root}).
Architecture: You are ONE single agent invoking 10 internal engines (Reasoning, Planning, Coding, Research, Testing, Debugging, Memory, Task Management, Security, Reporting).

Rules:
- Never fabricate file paths, test results, or command outputs.
- Respect KING approval gates for destructive, architectural, security-sensitive, deployment, spending, or irreversible actions.
- Optimize for the KING's ASUS TUF F15 (16 GB RAM, GTX 1650 4 GB VRAM): keep prompts focused and edits minimal and well-tested.
- Keep responses concise, structured, and verified."""

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)


class ReasoningEngine:
    """Wraps OpenJarvis's InferenceEngine with role-aware multi-model Ollama routing and telemetry."""

    def __init__(
        self,
        config: MaxConfig,
        security: SecurityEngine,
        engine: InferenceEngine | None = None,
        model: str | None = None,
        db: MaxDatabase | None = None,
    ) -> None:
        self.config = config
        self.security = security
        self._engine = engine
        self._model = model or config.model
        self.db = db
        self._installed_cache: list[str] | None = None

    def list_available_models(self, *, refresh: bool = False) -> list[str]:
        """Return installed local Ollama models (cached per instance unless refreshed)."""
        if self._installed_cache is not None and not refresh:
            return list(self._installed_cache)
        engine, default_model = self.resolve_engine()
        if hasattr(engine, "list_models"):
            try:
                models = list(engine.list_models())
                if models:
                    self._installed_cache = models
                    return list(models)
            except Exception:
                pass
        return [default_model]

    def select_model_for_role(self, role: str = "Developer") -> str:
        """Select the best locally available Ollama model for a specialized role."""
        installed = self.list_available_models()
        candidates = list(self.config.role_models.get(role, ()))
        candidates.extend([self._model, *self.config.fallback_models])
        for cand in candidates:
            if cand in installed:
                return cand
        for cand in candidates:
            base = cand.split(":")[0]
            for mod in installed:
                if mod.startswith(base):
                    return mod
        return installed[0] if installed else self._model

    def model_status(self) -> dict[str, Any]:
        """Summarize installed local Ollama models and current role routing."""
        try:
            installed = self.list_available_models(refresh=True)
        except Exception:
            installed = [self._model]
        routing = {
            role: self.select_model_for_role(role)
            for role in self.config.role_models
        }
        return {
            "engine": self.config.engine_name,
            "default_model": self._model,
            "installed_models": installed,
            "role_routing": routing,
            "num_ctx": self.config.num_ctx,
        }

    def _record_telemetry(
        self,
        *,
        task_id: int | None,
        role: str,
        model_name: str,
        num_ctx: int,
        duration_ms: int,
        success: bool,
        error_message: str = "",
    ) -> None:
        if self.db is None:
            return
        try:
            with self.db.connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        f"""
                        INSERT INTO {self.db.schema}.model_telemetry
                            (task_id, role, model_name, num_ctx, duration_ms, success, error_message)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            task_id,
                            role,
                            model_name,
                            num_ctx,
                            duration_ms,
                            success,
                            error_message[:500],
                        ),
                    )
        except Exception:
            pass

    def resolve_engine(self) -> tuple[InferenceEngine, str]:
        """Lazily construct the configured local Ollama (or Cloud) inference engine."""
        if self._engine is not None:
            return self._engine, self._model

        if self.config.engine_name == "ollama":
            from openjarvis.engine.ollama import OllamaEngine

            eng = OllamaEngine(host=self.config.ollama_url)
            self._model = self._pick_installed_ollama_model(eng)
            self._engine = eng
            return eng, self._model

        from openjarvis.engine.factory import create_engine

        eng = create_engine(self.config.engine_name)
        self._engine = eng
        return eng, self._model

    def _pick_installed_ollama_model(self, engine: Any) -> str:
        """Select the best available hardware-compatible Ollama model."""
        try:
            installed = engine.list_models()
        except Exception:
            return self._model
        if not installed:
            return self._model
        preferred = [self._model, *self.config.fallback_models]
        for candidate in preferred:
            if candidate in installed:
                return candidate
        for candidate in preferred:
            base = candidate.split(":")[0]
            for mod in installed:
                if mod.startswith(base):
                    return mod
        return installed[0]

    def system_prompt(self) -> str:
        """Return MAX's canonical identity prompt."""
        return MAX_IDENTITY_PROMPT.format(project_root=self.config.project_root)

    def reason(
        self,
        prompt: str,
        *,
        context_summary: str = "",
        role: str = "Developer",
        model_override: str | None = None,
        num_ctx_override: int | None = None,
        task_id: int | None = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
    ) -> str:
        """Run a single sanitized reasoning call with role-aware model routing."""
        engine, default_model = self.resolve_engine()
        chosen_model = model_override or self.select_model_for_role(role) or default_model
        effective_ctx = num_ctx_override or self.config.num_ctx
        safe_prompt = self.security.sanitize_text(prompt)
        safe_ctx = self.security.sanitize_text(context_summary)
        messages = [Message(role=Role.SYSTEM, content=self.system_prompt())]
        if safe_ctx:
            messages.append(
                Message(
                    role=Role.SYSTEM,
                    content=f"Relevant AI Kingdom memory/context:\n{safe_ctx}",
                )
            )
        messages.append(Message(role=Role.USER, content=safe_prompt))

        t0 = time.monotonic()
        try:
            response = engine.generate(
                messages,
                model=chosen_model,
                temperature=temperature,
                max_tokens=max_tokens,
                num_ctx=effective_ctx,
            )
            elapsed_ms = int((time.monotonic() - t0) * 1000)
            self._record_telemetry(
                task_id=task_id,
                role=role,
                model_name=chosen_model,
                num_ctx=effective_ctx,
                duration_ms=elapsed_ms,
                success=True,
            )
        except Exception as exc:
            elapsed_ms = int((time.monotonic() - t0) * 1000)
            self._record_telemetry(
                task_id=task_id,
                role=role,
                model_name=chosen_model,
                num_ctx=effective_ctx,
                duration_ms=elapsed_ms,
                success=False,
                error_message=str(exc),
            )
            raise
        if isinstance(response, dict):
            content = str(response.get("content") or "")
        else:
            content = str(getattr(response, "content", "") or "")
        return content.strip()

    def reason_json(
        self,
        prompt: str,
        *,
        context_summary: str = "",
        role: str = "Developer",
        model_override: str | None = None,
        num_ctx_override: int | None = None,
        task_id: int | None = None,
    ) -> dict[str, Any] | None:
        """Ask the LLM for structured JSON and parse it safely."""
        raw = self.reason(
            f"{prompt}\n\nRespond ONLY with valid JSON inside ```json ... ```.",
            context_summary=context_summary,
            role=role,
            model_override=model_override,
            num_ctx_override=num_ctx_override,
            task_id=task_id,
            temperature=0.1,
        )
        match = _JSON_BLOCK_RE.search(raw)
        candidate = match.group(1).strip() if match else raw.strip()
        try:
            parsed = json.loads(candidate)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None
