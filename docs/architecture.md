# AI Kingdom — System Architecture

## Overview

AI Kingdom consists of three integrated layers inside `d:\AI_KINGDOM`:

1. **Game Client (`game/AIKingdom/`):** Unreal Engine C++ project (`AIKingdom.uproject`, `Source/AIKingdom/`). Includes `KingdomCore` (HTTP/JSON client), `UKingdomBridgeSubsystem` (`UGameInstanceSubsystem` with typed `FKingdomWorldInfo` & Blueprint delegates), `AKingdomWorldManager` (level sync actor), `AKingdomNPC` (interactable NPC actor), `AKingdomGameMode` (simulation controls), and `UKingdomHUDWidget` (UMG `UUserWidget` HUD base).
2. **Backend API (`backend/AIKingdom/`):** FastAPI service exposing the Royal Command Center (`/dashboard`), world simulation (`/world`, `/world/tick`), NPC management & dialogue (`/npcs`, `/npcs/seed`, `/npcs/{id}/interact`), and core agent/task REST APIs (`/health`, `/stats`, `/agents`, `/tasks`, `/memories`, `/conversations`, `/activity`) backed by PostgreSQL (`localhost:5433`, database `ai_kingdom`).
3. **Autonomous AI Developer (`MAX` via `JARVIS/openjarvis/src/openjarvis/max/`):** Single Level 4 autonomous developer agent (Labrador Retriever) backed by local Ollama (`qwen2.5-coder:3b` with role-aware multi-model routing) and PostgreSQL (`max.*` schema, `20` tables).

## MAX Internal Capabilities (Stage 1–3)

- **Core 10 Engines:** Reasoning (Multi-Model Ollama Router + telemetry), Planning (dependency-aware steps + mid-task replanning), Coding (workspace jail + branch checkpoints), Research (codebase index & discovery), Testing (RAM-aware pytest & compileall), Debugging (error-signature matching + iterative self-healing repair), Memory (PG native `tsvector`/GIN full-text recall + episodic retrospectives), Task Management (priority/cooldown queue synced with `public.tasks`), Security & KING Approval Center (`approval_requests` with diff/impact/rollback/TTL + batch decisions), and Reporting.
- **Expansion 10 Modules:** Self-Improvement (`improvement_proposals`), Multi-Agent Orchestrator (7 specialized internal roles: `Architect`, `Research`, `Developer`, `Tester`, `SecurityAuditor`, `IndependentCodeReviewer`, `Documentation`), Project Vision (`project_goals`), Dependency Intelligence (`pyproject.toml` + `AIKingdom.Build.cs`), Independent Code Review (`code_reviews` pre-completion gate), Autonomous Recovery & Loop Controller (`loop_state` circuit breaker), Documentation Intelligence (`docs-sync`), Performance Optimization (CPU/RAM/GTX 1650 VRAM telemetry), optional Visual Computer Interaction (KING-gated), and optional Voice Command System.
- **Liquid Glass Consoles:** MAX Developer Console (`http://127.0.0.1:8000/v1/max/ui`) and AI Kingdom Royal Command Center (`http://127.0.0.1:8010/dashboard`).

## Configuration & Security

- Database connection settings are loaded from environment variables or `d:\AI_KINGDOM\.env` (gitignored; template in `.env.example`).
- No database credentials are hardcoded in Python source files.
- High-risk operations (destructive actions, security-sensitive edits, protected `openjarvis/max/` edits, dependency upgrades, desktop UI actions, self-modification proposals, public deployment, external spending, irreversible rollbacks) require explicit KING approval via `max approvals` / `max approve <id>` or the Liquid Glass KING Approval Center.

## Running Tests & Services

```powershell
# Run AI Kingdom backend + MAX Stage 3 tests
d:\AI_KINGDOM\JARVIS\openjarvis\.venv\Scripts\python.exe -m pytest d:\AI_KINGDOM\backend\tests d:\AI_KINGDOM\JARVIS\openjarvis\tests\test_max_agent.py -q

# Start AI Kingdom backend + MAX API + Web UI in one command
powershell -ExecutionPolicy Bypass -File d:\AI_KINGDOM\scripts\start_max.ps1 -OpenBrowser
```
