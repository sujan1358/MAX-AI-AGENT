"""Optional Voice Command System for MAX.

Provides modular Speech-to-Text (STT) / Text-to-Speech (TTS) capability checks,
text fallback command parsing, status announcements, and KING confirmation gates
for sensitive voice-triggered instructions.
"""

from __future__ import annotations

import importlib.util
from typing import Any

from .config import MaxConfig
from .db import MaxDatabase
from .security import RiskTier, SecurityEngine


class VoiceCommandEngine:
    """Modular voice interface with graceful fallback when audio hardware is absent."""

    _SENSITIVE_KEYWORDS = (
        "delete",
        "drop",
        "reset",
        "upgrade",
        "deploy",
        "push",
        "modify max",
        "credential",
        "secret",
    )

    def __init__(
        self,
        config: MaxConfig,
        db: MaxDatabase,
        security: SecurityEngine,
    ) -> None:
        self.config = config
        self.db = db
        self.security = security

    def status(self) -> dict[str, Any]:
        """Inspect installed optional voice dependencies."""
        has_faster_whisper = importlib.util.find_spec("faster_whisper") is not None
        has_sounddevice = importlib.util.find_spec("sounddevice") is not None
        has_soundfile = importlib.util.find_spec("soundfile") is not None
        has_pyttsx3 = importlib.util.find_spec("pyttsx3") is not None
        return {
            "enabled": True,
            "stt_ready": has_faster_whisper and has_sounddevice and has_soundfile,
            "faster_whisper_available": has_faster_whisper,
            "audio_io_available": has_sounddevice and has_soundfile,
            "tts_pyttsx3_available": has_pyttsx3,
            "fallback_mode": "text",
        }

    def requires_confirmation(self, transcript: str) -> bool:
        """Return True if the voice instruction appears sensitive and needs KING confirmation."""
        lowered = transcript.lower()
        return any(keyword in lowered for keyword in self._SENSITIVE_KEYWORDS)

    def handle_transcript(
        self,
        transcript: str,
        *,
        confirmed: bool = False,
        task_id: int | None = None,
    ) -> dict[str, Any]:
        """Process a voice instruction (or text fallback) with sensitive-action gating."""
        cleaned = transcript.strip()
        if not cleaned:
            return {"accepted": False, "reason": "Empty transcript"}

        if self.requires_confirmation(cleaned) and not confirmed:
            approval_id = self.security.request_approval(
                action_type="irreversible_operation",
                description=f"Voice instruction requires KING confirmation: {cleaned}",
                task_id=task_id,
                payload={"transcript": cleaned},
                risk_tier=RiskTier.HIGH,
            )
            return {
                "accepted": False,
                "status": "confirmation_required",
                "approval_id": approval_id,
                "transcript": cleaned,
            }

        self.db.log_audit(
            "voice",
            "handle_transcript",
            task_id=task_id,
            target="voice_command",
            details={"transcript": cleaned, "confirmed": confirmed},
        )
        return {
            "accepted": True,
            "status": "ready",
            "transcript": cleaned,
        }

    def format_status_announcement(self, summary: dict[str, Any]) -> str:
        """Build a concise spoken status summary for KING."""
        counts = summary.get("task_counts", {})
        pending = counts.get("pending", 0)
        completed = counts.get("completed", 0)
        failed = counts.get("failed", 0)
        approvals = summary.get("pending_approvals", 0)
        return (
            f"MAX status report: {completed} completed tasks, {pending} pending, "
            f"{failed} failed, and {approvals} actions awaiting KING approval."
        )

    def speak(self, text: str) -> dict[str, Any]:
        """Attempt local TTS output when `pyttsx3` is available, otherwise return text."""
        if importlib.util.find_spec("pyttsx3") is None:
            return {"spoken": False, "mode": "text_fallback", "text": text}
        try:
            import pyttsx3  # type: ignore[import-not-found]

            engine = pyttsx3.init()
            engine.say(text)
            engine.runAndWait()
            return {"spoken": True, "mode": "pyttsx3", "text": text}
        except Exception as exc:
            return {"spoken": False, "mode": "text_fallback", "text": text, "error": str(exc)}
