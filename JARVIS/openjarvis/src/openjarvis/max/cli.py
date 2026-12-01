"""CLI entry point for MAX — AI Kingdom Autonomous AI Developer."""

from __future__ import annotations

import json
import sys

import click

from openjarvis.max.agent import MaxAgent
from openjarvis.max.config import load_max_config
from openjarvis.max.db import MaxDatabase


def _make_agent(*, ensure_db: bool = True) -> MaxAgent:
    return MaxAgent(max_config=load_max_config(), ensure_db=ensure_db)


@click.group(
    help="MAX — AI Kingdom Level 4 Autonomous AI Developer (Labrador Retriever)",
    invoke_without_command=True,
)
@click.pass_context
def max_cli(ctx: click.Context) -> None:
    """MAX command group."""
    if ctx.invoked_subcommand is None:
        click.echo(ctx.get_help())


@max_cli.command("init-db")
def init_db_cmd() -> None:
    """Create/verify MAX tables in the existing AI Kingdom PostgreSQL database."""
    cfg = load_max_config()
    db = MaxDatabase(cfg)
    db.ensure_schema()
    health = db.health_check()
    click.echo(
        f"PostgreSQL schema '{health['schema']}' ready with {len(health['tables'])} tables: "
        + ", ".join(health["tables"])
    )


@max_cli.command("status")
def status_cmd() -> None:
    """Show MAX health, database connection, and status report."""
    agent = _make_agent()
    health = agent.db.health_check()
    click.echo(f"DB Connected: {health['connected']} | Schema: {health['schema']}")
    click.echo(agent.reporting.format_text_report())


@max_cli.command("index")
def index_cmd() -> None:
    """Index AI Kingdom codebase and save an architecture snapshot."""
    agent = _make_agent()
    result = agent.research.analyse_architecture(save_snapshot=True)
    click.echo(result["summary"])
    for f in result["findings"]:
        click.echo(f"  - [{f['priority']}] {f['title']}")


@max_cli.command("discover")
@click.option(
    "--no-enqueue", is_flag=True, help="Report findings without adding tasks."
)
def discover_cmd(no_enqueue: bool) -> None:
    """Discover development opportunities in AI Kingdom."""
    agent = _make_agent()
    res = agent.tasks.discover_opportunities(enqueue_new=not no_enqueue)
    click.echo(res["summary"])
    click.echo(
        f"Enqueued {len(res['enqueued_task_ids'])} task(s): {res['enqueued_task_ids']}"
    )


@max_cli.command("enqueue")
@click.argument("title")
@click.option("--description", "-d", default="", help="Detailed task description.")
@click.option(
    "--priority", "-p", default=50, type=int, help="Priority (higher runs first)."
)
def enqueue_cmd(title: str, description: str, priority: int) -> None:
    """Queue a development task for MAX."""
    agent = _make_agent()
    tid = agent.tasks.enqueue(title, description, source="king_cli", priority=priority)
    click.echo(f"Queued task #{tid}: {title}")


@max_cli.command("run")
@click.option(
    "--no-discover", is_flag=True, help="Do not auto-discover if queue is empty."
)
@click.option(
    "--offline", is_flag=True, help="Run deterministic plan/checks without calling LLM."
)
def run_cmd(no_discover: bool, offline: bool) -> None:
    """Run one autonomous MAX development cycle."""
    agent = _make_agent()
    outcome = agent.run_autonomous_cycle(
        discover_if_empty=not no_discover,
        use_llm=not offline,
    )
    click.echo(json.dumps(outcome, indent=2, default=str))


@max_cli.command("ask")
@click.argument("prompt", nargs=-1, required=True)
def ask_cmd(prompt: tuple[str, ...]) -> None:
    """Ask MAX a direct question or give an instruction."""
    agent = _make_agent()
    res = agent.run(" ".join(prompt))
    click.echo(res.content)


@max_cli.command("chat")
def chat_cmd() -> None:
    """Start an interactive terminal chat session with MAX."""
    agent = _make_agent()
    click.echo(
        "MAX (Labrador Retriever) reporting for duty, KING! Type 'exit' to quit."
    )
    while True:
        try:
            line = click.prompt("KING", prompt_suffix="> ")
        except (EOFError, KeyboardInterrupt):
            break
        if line.strip().lower() in {"exit", "quit"}:
            break
        res = agent.run(line)
        click.echo(f"MAX> {res.content}\n")


@max_cli.command("tasks")
@click.option("--status", default=None, help="Filter by status.")
def tasks_cmd(status: str | None) -> None:
    """List MAX tasks stored in PostgreSQL."""
    agent = _make_agent()
    for t in agent.tasks.list_tasks(status=status):
        click.echo(f"[#{t['id']}] ({t['status']}, prio={t['priority']}) {t['title']}")


@max_cli.command("retry")
@click.argument("task_id", type=int)
def retry_cmd(task_id: int) -> None:
    """Re-queue a failed or blocked task for execution."""
    agent = _make_agent()
    try:
        row = agent.tasks.retry_task(task_id)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(f"Re-queued task #{row['id']}: {row['title']}")


@max_cli.command("delete")
@click.argument("task_id", type=int)
def delete_cmd(task_id: int) -> None:
    """Remove a task from MAX's PostgreSQL queue."""
    agent = _make_agent()
    if not agent.tasks.delete_task(task_id):
        raise click.ClickException(f"Task #{task_id} not found")
    click.echo(f"Deleted task #{task_id}.")


@max_cli.command("approvals")
def approvals_cmd() -> None:
    """List pending KING approval requests."""
    agent = _make_agent()
    pending = agent.security.list_approvals("pending")
    if not pending:
        click.echo("No pending KING approvals.")
        return
    for ap in pending:
        click.echo(
            f"[#{ap['id']}] ({ap['risk_tier']}) {ap['action_type']}: {ap['description']}"
        )


def _decide_approval_cli(approval_id: int, *, approve: bool) -> None:
    agent = _make_agent()
    try:
        row = agent.security.decide_approval(
            approval_id, approve=approve, decided_by="KING"
        )
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    verb = "Approved" if approve else "Denied"
    click.echo(f"{verb} #{row['id']} (task #{row['task_id']}).")


@max_cli.command("approve")
@click.argument("approval_id", type=int)
def approve_cmd(approval_id: int) -> None:
    """Approve a pending KING gate request."""
    _decide_approval_cli(approval_id, approve=True)


@max_cli.command("deny")
@click.argument("approval_id", type=int)
def deny_cmd(approval_id: int) -> None:
    """Deny a pending KING gate request."""
    _decide_approval_cli(approval_id, approve=False)


@max_cli.command("report")
def report_cmd() -> None:
    """Print MAX's current report to the KING."""
    agent = _make_agent()
    click.echo(agent.reporting.format_text_report())


@max_cli.command("loop")
@click.option("--interval", default=30.0, type=float, help="Sleep seconds when idle.")
@click.option("--cycles", default=None, type=int, help="Max cycles (omit for continuous).")
@click.option("--offline", is_flag=True, help="Run deterministic checks without LLM.")
@click.option("--no-discover", is_flag=True, help="Do not auto-discover when queue is empty.")
def loop_cmd(
    interval: float,
    cycles: int | None,
    offline: bool,
    no_discover: bool,
) -> None:
    """Run MAX in continuous Level 4 autonomous developer mode."""
    agent = _make_agent()
    click.echo("MAX autonomous loop started (Ctrl+C to stop)...")
    outcomes = agent.run_loop(
        interval_seconds=interval,
        max_cycles=cycles,
        discover_if_empty=not no_discover,
        use_llm=not offline,
    )
    click.echo(json.dumps(outcomes, indent=2, default=str))


@max_cli.command("sync-repo")
@click.option("--remote", default="origin", help="Git remote name.")
@click.option("--branch", default="main", help="Target branch to push.")
@click.option("--repo", default=None, help="Optional repo path override.")
def sync_repo_cmd(remote: str, branch: str, repo: str | None) -> None:
    """Push committed updates to the KING-approved GitHub repository."""
    from pathlib import Path

    agent = _make_agent()
    res = agent.coding.push_to_remote(
        remote=remote,
        branch=branch,
        repo_path=Path(repo) if repo else None,
    )
    click.echo(json.dumps(res, indent=2))


def main() -> None:
    """Console entry point for ``max``."""
    if sys.platform == "win32":
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                try:
                    stream.reconfigure(encoding="utf-8", errors="replace")
                except (AttributeError, OSError):
                    pass
    max_cli()


__all__ = ["max_cli", "main"]
