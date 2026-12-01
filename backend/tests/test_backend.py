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
    NpcInteractPayload,
    UpdateNpcPayload,
    UpdateTaskStatusPayload,
    UpdateWorldPayload,
    UpsertNpcPayload,
    create_app,
)
from AIKingdom.config import load_settings  # noqa: E402
from AIKingdom.simulation import (  # noqa: E402
    STARTER_NPCS,
    generate_ai_npc_reply,
    generate_npc_reply,
    next_world_values,
)


class _FakeDB:
    def __init__(self, *, fail_ping: bool = False) -> None:
        self.fail_ping = fail_ping
        self.tasks: list[dict[str, Any]] = []
        self.memories: list[dict[str, Any]] = []
        self.conversations: list[dict[str, Any]] = []
        self.world: dict[str, Any] = {
            "id": 1,
            "kingdom_name": "AI Kingdom",
            "day": 1,
            "time_of_day": "Morning",
            "prosperity": 50,
            "treasury": 1000,
            "alert_level": "Peaceful",
        }
        self.npcs: list[dict[str, Any]] = []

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

    def search_memories(
        self, query: str, agent_id: int = 1, limit: int = 25
    ) -> list[dict[str, Any]]:
        q = query.lower()
        return [
            m
            for m in self.memories
            if m["agent_id"] == agent_id and q in m["content"].lower()
        ][:limit]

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

    def get_world_state(self) -> dict[str, Any]:
        return dict(self.world)

    def update_world_state(self, **kwargs: Any) -> dict[str, Any]:
        for k, v in kwargs.items():
            if v is not None:
                self.world[k] = v
        return dict(self.world)

    def list_npcs(self, limit: int = 100) -> list[dict[str, Any]]:
        return self.npcs[:limit]

    def upsert_npc(self, **kwargs: Any) -> dict[str, Any]:
        for row in self.npcs:
            if row["name"] == kwargs["name"]:
                row.update(kwargs)
                return row
        row = {"id": len(self.npcs) + 1, **kwargs}
        self.npcs.append(row)
        return row

    def update_npc(self, npc_id: int, **kwargs: Any) -> dict[str, Any] | None:
        for row in self.npcs:
            if row["id"] == npc_id:
                for k, v in kwargs.items():
                    if v is not None:
                        row[k] = v
                return row
        return None

    def seed_starter_npcs(self) -> list[dict[str, Any]]:
        return [self.upsert_npc(**npc) for npc in STARTER_NPCS]

    def advance_world_tick(self) -> dict[str, Any]:
        nxt = next_world_values(self.world, len(self.npcs), len(self.tasks))
        self.world.update(nxt)
        return dict(self.world)

    def interact_with_npc(
        self, npc_id: int, message: str, *, use_ai: bool = False
    ) -> dict[str, Any] | None:
        for row in self.npcs:
            if row["id"] == npc_id:
                if use_ai:
                    reply, source = generate_ai_npc_reply(
                        row, self.world, message, max_api_url="http://127.0.0.1:9/unused"
                    )
                else:
                    reply, source = generate_npc_reply(row, self.world, message), "rule"
                return {"npc": row, "world": self.world, "reply": reply, "source": source}
        return None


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

    world = _find_route(app, "GET", "/world").endpoint()
    assert world["kingdom_name"] == "AI Kingdom"
    updated_world = _find_route(app, "PUT", "/world").endpoint(
        UpdateWorldPayload(day=2, prosperity=75)
    )
    assert updated_world["day"] == 2
    assert updated_world["prosperity"] == 75

    npc = _find_route(app, "POST", "/npcs").endpoint(
        UpsertNpcPayload(name="Sir Byte", role="Royal Guard", location="Gatehouse")
    )
    assert npc["id"] == 1
    assert _find_route(app, "GET", "/npcs").endpoint()["count"] == 1
    patched_npc = _find_route(app, "PATCH", "/npcs/{npc_id}").endpoint(
        1, UpdateNpcPayload(mood="Alert")
    )
    assert patched_npc["mood"] == "Alert"

    seeded = _find_route(app, "POST", "/npcs/seed").endpoint()
    assert seeded["count"] == len(STARTER_NPCS)

    ticked = _find_route(app, "POST", "/world/tick").endpoint()
    assert ticked["time_of_day"] == "Afternoon"

    chat_res = _find_route(app, "POST", "/npcs/{npc_id}/interact").endpoint(
        1, NpcInteractPayload(message="Report kingdom status")
    )
    assert "Prosperity" in chat_res["reply"]

    dash_html = _find_route(app, "GET", "/dashboard").endpoint()
    assert "AI Kingdom — Royal Command Center" in dash_html.body.decode("utf-8")

    mem_search = _find_route(app, "GET", "/memories/search").endpoint(q="initialized")
    assert mem_search["count"] == 1

    ai_chat = _find_route(app, "POST", "/npcs/{npc_id}/interact").endpoint(
        1, NpcInteractPayload(message="Report status", use_ai=True)
    )
    assert ai_chat["source"] == "rule_fallback"
    assert "Prosperity" in ai_chat["reply"]

