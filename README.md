# MAX-AI-AGENT

**MAX** (Character: Labrador Retriever) is a dedicated **Level 4 Autonomous AI Developer** built for the **AI Kingdom** project, powered by a customized OpenJarvis core, **Ollama** local inference (`qwen2.5-coder:3b`), **PostgreSQL**, and **FastAPI**.

## Architecture (Single Agent, 10 Internal Engines)

MAX operates as **one** unified agent (`MaxAgent` in `JARVIS/openjarvis/src/openjarvis/max/agent.py`) composed of 10 internal engines:

1. **Reasoning Engine** (`reasoning.py`) — Local Ollama / optional cloud LLM interface
2. **Planning Engine** (`planning.py`) — Risk-classified step planning stored in PostgreSQL
3. **Coding Engine** (`coding.py`) — Workspace-jailed file edits, Git checkpoints, safe remote sync
4. **Research Engine** (`research.py`) — Incremental Python AST & Unreal C++ symbol indexer + opportunity discovery
5. **Testing Engine** (`testing.py`) — RAM-guarded `pytest` & syntax runner
6. **Debugging Engine** (`debugging.py`) — Traceback signatures & PostgreSQL error-solution memory
7. **Memory Engine** (`memory.py`) — Persistent facts, architecture snapshots, technical decisions, dev history
8. **Task Management Engine** (`tasks.py`) — PostgreSQL `SKIP LOCKED` queue, priorities, crash-recovery checkpoints
9. **Security Engine** (`security.py`) — AI Kingdom workspace jail, secret stripping, and KING approval gates
10. **Reporting Engine** (`reporting.py`) — Structured reports & approval briefs for the KING

## Repository Layout

- `JARVIS/openjarvis/src/openjarvis/max/` — MAX core agent, 10 internal engines, FastAPI `/v1/max/*` routes, and `max` CLI
- `JARVIS/openjarvis/tests/test_max_agent.py` — Unit tests for MAX
- `backend/AIKingdom/` — AI Kingdom FastAPI backend (`/health`, `/agents`, `/tasks`, `/memories`, `/conversations`, `/activity`)
- `backend/tests/test_backend.py` — Backend unit tests
- `game/AIKingdom/` — Unreal Engine C++ source and configuration (`Source/`, `Config/`, `AIKingdom.uproject`)
- `docs/architecture.md` — AI Kingdom architecture overview
- `scripts/sync_max_repo.ps1` — Clean sync & push helper for this repository

## Quick Start

```powershell
cd JARVIS\openjarvis
uv sync --extra desktop --extra dev --group desktop-native

uv run max init-db       # Create max.* tables in PostgreSQL (ai_kingdom)
uv run max index         # Index AI Kingdom codebase
uv run max status        # View MAX status & report
uv run max discover      # Discover & enqueue development tasks
uv run max run           # Run one autonomous cycle
uv run max loop          # Run continuous Level 4 autonomous mode
uv run max chat          # Interactive chat with MAX
```
