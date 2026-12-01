"""FastAPI application for the AI Kingdom game & agent backend."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from AIKingdom.db import KingdomDatabase


class CreateTaskPayload(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str = ""
    assigned_agent_id: int = 1


class UpdateTaskStatusPayload(BaseModel):
    status: str = Field(..., min_length=1, max_length=20)


class CreateMemoryPayload(BaseModel):
    content: str = Field(..., min_length=1)
    agent_id: int = 1


class CreateConversationPayload(BaseModel):
    speaker: str = "King"
    message: str = Field(..., min_length=1)
    agent_id: int = 1


def create_app(db: KingdomDatabase | None = None) -> FastAPI:
    """Create the AI Kingdom FastAPI application."""
    repo = db or KingdomDatabase()
    app = FastAPI(title="AI Kingdom Backend", version="0.1.0")
    app.state.db = repo

    @app.get("/health")
    def health() -> dict[str, Any]:
        try:
            version = repo.ping()
            return {"status": "ok", "database": "connected", "postgres_version": version}
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"Database unreachable: {exc}")

    @app.get("/agents")
    def get_agents() -> dict[str, Any]:
        agents = repo.list_agents()
        return {"agents": agents, "count": len(agents)}

    @app.get("/tasks")
    def get_tasks(limit: int = 50) -> dict[str, Any]:
        tasks = repo.list_tasks(limit=limit)
        return {"tasks": tasks, "count": len(tasks)}

    @app.post("/tasks", status_code=201)
    def post_task(payload: CreateTaskPayload) -> dict[str, Any]:
        return repo.create_task(
            payload.title,
            payload.description,
            assigned_agent_id=payload.assigned_agent_id,
        )

    @app.patch("/tasks/{task_id}")
    def patch_task(task_id: int, payload: UpdateTaskStatusPayload) -> dict[str, Any]:
        try:
            updated = repo.update_task_status(task_id, payload.status)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        if not updated:
            raise HTTPException(status_code=404, detail=f"Task #{task_id} not found")
        return updated

    @app.get("/stats")
    def get_stats() -> dict[str, int]:
        return repo.get_stats()

    @app.get("/memories")
    def get_memories(agent_id: int = 1, limit: int = 50) -> dict[str, Any]:
        items = repo.list_memories(agent_id=agent_id, limit=limit)
        return {"memories": items, "count": len(items)}

    @app.post("/memories", status_code=201)
    def post_memory(payload: CreateMemoryPayload) -> dict[str, Any]:
        return repo.add_memory(payload.content, agent_id=payload.agent_id)

    @app.get("/conversations")
    def get_conversations(agent_id: int = 1, limit: int = 50) -> dict[str, Any]:
        items = repo.list_conversations(agent_id=agent_id, limit=limit)
        return {"conversations": items, "count": len(items)}

    @app.post("/conversations", status_code=201)
    def post_conversation(payload: CreateConversationPayload) -> dict[str, Any]:
        return repo.add_conversation(
            payload.speaker,
            payload.message,
            agent_id=payload.agent_id,
        )

    @app.get("/activity")
    def get_activity(limit: int = 50) -> dict[str, Any]:
        items = repo.list_activity(limit=limit)
        return {"activity": items, "count": len(items)}

    return app


app = create_app()
