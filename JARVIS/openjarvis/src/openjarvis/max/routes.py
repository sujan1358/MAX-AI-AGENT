"""FastAPI endpoints for MAX (AI Kingdom Autonomous AI Developer)."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from openjarvis.max.agent import MaxAgent

router = APIRouter(prefix="/v1/max", tags=["max"])

_DASHBOARD_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><title>MAX — AI Kingdom Autonomous Developer</title>
<style>
  body { font-family: system-ui, sans-serif; background: #0f172a; color: #e2e8f0; margin: 0; padding: 24px; }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 16px; max-width: 1200px; margin: 0 auto; }
  .card { background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 16px; }
  h1, h2 { margin: 0 0 12px; color: #f8fafc; }
  button { background: #2563eb; color: #fff; border: none; border-radius: 8px; padding: 8px 14px; cursor: pointer; margin: 4px 4px 4px 0; }
  button.warn { background: #dc2626; } button.ok { background: #16a34a; }
  input, textarea { width: 100%; box-sizing: border-box; background: #0f172a; color: #f8fafc; border: 1px solid #475569; border-radius: 8px; padding: 8px; margin: 6px 0; }
  pre { background: #020617; padding: 10px; border-radius: 8px; overflow-x: auto; font-size: 12px; white-space: pre-wrap; }
  .item { border-bottom: 1px solid #334155; padding: 8px 0; font-size: 14px; }
</style>
</head>
<body>
<div style="max-width:1200px;margin:0 auto 16px;display:flex;justify-content:space-between;align-items:center;">
  <h1>MAX — AI Kingdom Developer Console</h1>
  <div>
    <button onclick="refreshAll()">Refresh</button>
    <button onclick="postJson('/v1/max/index', {})">Index Codebase</button>
    <button class="ok" onclick="postJson('/v1/max/run', {discover_if_empty:true,use_llm:true})">Run Autonomous Cycle</button>
  </div>
</div>
<div class="grid">
  <div class="card"><h2>Status & Architecture</h2><pre id="statusBox">Loading...</pre></div>
  <div class="card"><h2>Ask MAX (KING Direct)</h2>
    <textarea id="askInput" rows="3" placeholder="Ask MAX or give an instruction..."></textarea>
    <button onclick="askMax()">Send to MAX</button>
    <pre id="askOut"></pre>
  </div>
  <div class="card"><h2>Pending KING Approvals</h2><div id="approvalsBox">None</div></div>
  <div class="card"><h2>Task Queue</h2>
    <input id="taskTitle" placeholder="New task title" />
    <input id="taskDesc" placeholder="Description (optional)" />
    <button onclick="enqueueTask()">Enqueue Task</button>
    <div id="tasksBox">Loading...</div>
  </div>
</div>
<script>
async function api(url, opts) { const r = await fetch(url, opts); return r.json(); }
async function postJson(url, body) {
  const res = await api(url, {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)});
  await refreshAll();
  return res;
}
async function askMax() {
  const prompt = document.getElementById('askInput').value.trim();
  if (!prompt) return;
  document.getElementById('askOut').textContent = 'Thinking...';
  const res = await api('/v1/max/ask', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({prompt})});
  document.getElementById('askOut').textContent = res.response || JSON.stringify(res);
}
async function enqueueTask() {
  const title = document.getElementById('taskTitle').value.trim();
  const description = document.getElementById('taskDesc').value.trim();
  if (!title) return;
  await postJson('/v1/max/tasks', {title, description, priority: 60});
  document.getElementById('taskTitle').value = '';
  document.getElementById('taskDesc').value = '';
}
async function refreshAll() {
  const rep = await api('/v1/max/report');
  document.getElementById('statusBox').textContent = rep.text || JSON.stringify(rep, null, 2);
  const ap = await api('/v1/max/approvals');
  document.getElementById('approvalsBox').innerHTML = ap.count ? ap.approvals.map(a =>
    `<div class="item"><b>#${a.id}</b> [${a.risk_tier}] ${a.action_type}: ${a.description}<br>
     <button class="ok" onclick="postJson('/v1/max/approvals/${a.id}/approve', {})">Approve</button>
     <button class="warn" onclick="postJson('/v1/max/approvals/${a.id}/deny', {})">Deny</button></div>`
  ).join('') : 'No pending KING approvals.';
  const tk = await api('/v1/max/tasks');
  document.getElementById('tasksBox').innerHTML = tk.tasks.map(t =>
    `<div class="item"><b>#${t.id}</b> [${t.status}] (prio=${t.priority}) ${t.title}</div>`
  ).join('');
}
refreshAll();
</script>
</body>
</html>"""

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


@router.get("/ui", response_class=HTMLResponse)
async def max_ui() -> HTMLResponse:
    return HTMLResponse(_DASHBOARD_HTML)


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
