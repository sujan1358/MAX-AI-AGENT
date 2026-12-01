"""1. Reasoning Engine — local-first LLM interface for MAX."""

from __future__ import annotations

import json
import re
from typing import Any

from openjarvis.core.types import Message, Role
from openjarvis.engine._stubs import InferenceEngine
from openjarvis.max.config import MaxConfig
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
    """Wraps OpenJarvis's InferenceEngine with MAX persona, model selection, and sanitization."""

    def __init__(
        self,
        config: MaxConfig,
        security: SecurityEngine,
        engine: InferenceEngine | None = None,
        model: str | None = None,
    ) -> None:
        self.config = config
        self.security = security
        self._engine = engine
        self._model = model or config.model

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
        temperature: float = 0.2,
        max_tokens: int = 1024,
    ) -> str:
        """Run a single sanitized reasoning call against the configured LLM."""
        engine, model = self.resolve_engine()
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

        response = engine.generate(
            messages,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            num_ctx=self.config.num_ctx,
        )
        if isinstance(response, dict):
            content = str(response.get("content") or "")
        else:
            content = str(getattr(response, "content", "") or "")
        return content.strip()

    def reason_json(
        self, prompt: str, *, context_summary: str = ""
    ) -> dict[str, Any] | None:
        """Ask the LLM for structured JSON and parse it safely."""
        raw = self.reason(
            f"{prompt}\n\nRespond ONLY with valid JSON inside ```json ... ```.",
            context_summary=context_summary,
            temperature=0.1,
        )
        match = _JSON_BLOCK_RE.search(raw)
        candidate = match.group(1).strip() if match else raw.strip()
        try:
            parsed = json.loads(candidate)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None
