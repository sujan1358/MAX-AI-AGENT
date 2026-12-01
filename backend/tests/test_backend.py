"""Tests for the AI Kingdom FastAPI backend."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi import HTTPException
from fastapi.routing import APIRoute

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from AIKingdom.app import (  # noqa: E402
    CreateConversationPayload,
    CreateMemoryPayload,
    CreateTaskPayload,
    UpdateTaskStatusPayload,
    create_app,
)
from AIKingdom.config import load_settings  # noqa: E402


class _FakeDB:
    def __init__(self, *, fail_ping: bool = False) -> None:
        self.fail_ping = fail_ping
        self.tasks: list[dict[str, Any]] = []
        self.memories: list[dict[str, Any]] = []
        self.conversations: list[dict[str, Any]] = []

    def ping(self) -> str:
        if self.fail_ping:
            raise RuntimeError("db offline")
        return "PostgreSQL 14.25 (test)"

    def list_agents(self) -> list[dict[str, Any]]:
        return [
            {
                "id": 1,
                "name": "MAX",
                "role": "Autonomous AI Developer",
                "status": "Idle",
            }
        ]

    def list_tasks(self, limit: int = 50) -> list[dict[str, Any]]:
        return self.tasks[:limit]

    def create_task(
        self, title: str, description: str = "", assigned_agent_id: int = 1
    ) -> dict[str, Any]:
        row = {
            "id": len(self.tasks) + 1,
            "title": title,
            "description": description,
            "assigned_agent_id": assigned_agent_id,
            "status": "Pending",
        }
        self.tasks.append(row)
        return row

    def update_task_status(self, task_id: int, status: str) -> dict[str, Any] | None:
        if status not in {"Pending", "In Progress", "Waiting Approval", "Done", "Failed"}:
            raise ValueError(f"Invalid task status: {status}")
        for row in self.tasks:
            if row["id"] == task_id:
                row["status"] = status
                return row
        return None

    def get_stats(self) -> dict[str, int]:
        return {
            "agents": 1,
            "tasks": len(self.tasks),
            "memories": len(self.memories),
            "conversations": len(self.conversations),
        }

    def list_memories(self, agent_id: int = 1, limit: int = 50) -> list[dict[str, Any]]:
        return [m for m in self.memories if m["agent_id"] == agent_id][:limit]

    def add_memory(self, content: str, agent_id: int = 1) -> dict[str, Any]:
        row = {"id": len(self.memories) + 1, "agent_id": agent_id, "content": content}
        self.memories.append(row)
        return row

    def list_conversations(
        self, agent_id: int = 1, limit: int = 50
    ) -> list[dict[str, Any]]:
        return [c for c in self.conversations if c["agent_id"] == agent_id][:limit]

    def add_conversation(
        self, speaker: str, message: str, agent_id: int = 1
    ) -> dict[str, Any]:
        row = {
            "id": len(self.conversations) + 1,
            "agent_id": agent_id,
            "speaker": "King" if speaker.lower() == "king" else "Agent",
            "message": message,
        }
        self.conversations.append(row)
        return row

    def list_activity(self, limit: int = 50) -> list[dict[str, Any]]:
        return []


def _find_route(app: Any, method: str, path: str) -> APIRoute:
    for route in app.routes:
        if isinstance(route, APIRoute) and route.path == path and method in route.methods:
            return route
    raise AssertionError(f"Route {method} {path} not registered")


def test_settings_loads_from_dotenv(tmp_path: Path, monkeypatch: Any) -> None:
    monkeypatch.delenv("AI_KINGDOM_DB_PASSWORD", raising=False)
    monkeypatch.delenv("PGPASSWORD", raising=False)
    (tmp_path / ".env").write_text(
        "AI_KINGDOM_DB_HOST=127.0.0.1\nAI_KINGDOM_DB_PORT=5439\nAI_KINGDOM_DB_PASSWORD=secret\n",
        encoding="utf-8",
    )
    settings = load_settings(tmp_path)
    assert settings.db_host == "127.0.0.1"
    assert settings.db_port == 5439
    assert settings.db_password == "secret"


def test_backend_endpoints() -> None:
    app = create_app(db=_FakeDB())  # type: ignore[arg-type]

    health_route = _find_route(app, "GET", "/health")
    assert health_route.endpoint()["status"] == "ok"

    agents_route = _find_route(app, "GET", "/agents")
    agents_res = agents_route.endpoint()
    assert agents_res["agents"][0]["name"] == "MAX"

    post_task = _find_route(app, "POST", "/tasks")
    assert post_task.status_code == 201
    created = post_task.endpoint(
        CreateTaskPayload(title="Add combat NPC", description="Phase 1")
    )
    assert created["id"] == 1
    assert _find_route(app, "GET", "/tasks").endpoint()["count"] == 1

    patched = _find_route(app, "PATCH", "/tasks/{task_id}").endpoint(
        1, UpdateTaskStatusPayload(status="Done")
    )
    assert patched["status"] == "Done"
    assert _find_route(app, "GET", "/stats").endpoint()["tasks"] == 1

    post_mem = _find_route(app, "POST", "/memories")
    assert post_mem.status_code == 201
    post_mem.endpoint(CreateMemoryPayload(content="MAX initialized backend"))
    assert _find_route(app, "GET", "/memories").endpoint()["count"] == 1

    post_conv = _find_route(app, "POST", "/conversations")
    assert post_conv.status_code == 201
    post_conv.endpoint(CreateConversationPayload(speaker="King", message="Status?"))
    conv_res = _find_route(app, "GET", "/conversations").endpoint()
    assert conv_res["conversations"][0]["speaker"] == "King"

    offline_app = create_app(db=_FakeDB(fail_ping=True))  # type: ignore[arg-type]
    with pytest.raises(HTTPException) as exc_info:
        _find_route(offline_app, "GET", "/health").endpoint()
    assert exc_info.value.status_code == 503
