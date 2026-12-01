"""FastAPI endpoints for MAX (AI Kingdom Autonomous AI Developer)."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from openjarvis.max.agent import MaxAgent

router = APIRouter(prefix="/v1/max", tags=["max"])

_max_agent: Optional[MaxAgent] = None


def _get_max() -> MaxAgent:
    global _max_agent
    if _max_agent is None:
        _max_agent = MaxAgent(ensure_db=True)
    return _max_agent


class EnqueueTaskRequest(BaseModel):
    title: str
    description: str = ""
    priority: int = 50


class AskMaxRequest(BaseModel):
    prompt: str


class RunCycleRequest(BaseModel):
    discover_if_empty: bool = True
    use_llm: bool = True


class RunLoopRequest(BaseModel):
    interval_seconds: float = 5.0
    max_cycles: int = 3
    discover_if_empty: bool = True
    use_llm: bool = True


@router.get("/status")
async def max_status() -> dict[str, Any]:
    agent = _get_max()
    return {
        "db": agent.db.health_check(),
        "report": agent.reporting.build_king_report(),
    }


@router.get("/report")
async def max_report() -> dict[str, Any]:
    agent = _get_max()
    return {
        "report": agent.reporting.build_king_report(),
        "text": agent.reporting.format_text_report(),
    }


@router.post("/index")
async def max_index() -> dict[str, Any]:
    return _get_max().research.analyse_architecture(save_snapshot=True)


@router.get("/tasks")
async def max_list_tasks(
    status: Optional[str] = None, limit: int = 25
) -> dict[str, Any]:
    tasks = _get_max().tasks.list_tasks(status=status, limit=limit)
    return {"tasks": tasks, "count": len(tasks)}


@router.post("/tasks")
async def max_enqueue_task(req: EnqueueTaskRequest) -> dict[str, Any]:
    task_id = _get_max().tasks.enqueue(
        req.title,
        req.description,
        source="king_api",
        priority=req.priority,
    )
    return {"task_id": task_id, "status": "queued"}


@router.post("/tasks/{task_id}/retry")
async def max_retry_task(task_id: int) -> dict[str, Any]:
    try:
        return _get_max().tasks.retry_task(task_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.delete("/tasks/{task_id}")
async def max_delete_task(task_id: int) -> dict[str, Any]:
    if not _get_max().tasks.delete_task(task_id):
        raise HTTPException(status_code=404, detail=f"Task #{task_id} not found")
    return {"deleted": True, "task_id": task_id}


@router.post("/run")
async def max_run_cycle(req: RunCycleRequest) -> dict[str, Any]:
    return _get_max().run_autonomous_cycle(
        discover_if_empty=req.discover_if_empty,
        use_llm=req.use_llm,
    )


@router.post("/loop")
async def max_run_loop(req: RunLoopRequest) -> dict[str, Any]:
    bounded = max(1, min(req.max_cycles, 10))
    outcomes = _get_max().run_loop(
        interval_seconds=req.interval_seconds,
        max_cycles=bounded,
        discover_if_empty=req.discover_if_empty,
        use_llm=req.use_llm,
    )
    return {"cycles": len(outcomes), "outcomes": outcomes}


@router.post("/ask")
async def max_ask(req: AskMaxRequest) -> dict[str, Any]:
    result = _get_max().run(req.prompt)
    return {"response": result.content, "metadata": result.metadata}


@router.get("/approvals")
async def max_list_approvals(status: str = "pending") -> dict[str, Any]:
    items = _get_max().security.list_approvals(status=status)
    return {"approvals": items, "count": len(items)}


@router.post("/approvals/{approval_id}/approve")
async def max_approve(approval_id: int) -> dict[str, Any]:
    try:
        return _get_max().security.decide_approval(
            approval_id, approve=True, decided_by="KING"
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/approvals/{approval_id}/deny")
async def max_deny(approval_id: int) -> dict[str, Any]:
    try:
        return _get_max().security.decide_approval(
            approval_id, approve=False, decided_by="KING"
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
