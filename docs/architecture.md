# AI Kingdom — System Architecture

## Overview

AI Kingdom consists of three integrated layers inside `d:\AI_KINGDOM`:

1. **Game Client (`game/AIKingdom/`):** Unreal Engine C++ project (`AIKingdom.uproject`, `Source/AIKingdom/`). `KingdomCore` provides the HTTP/JSON bridge (`HTTP`, `Json`, `JsonUtilities`) connecting Unreal Engine to the AI Kingdom FastAPI backend (`http://127.0.0.1:8010`) and MAX API (`http://127.0.0.1:8000`).
2. **Backend API (`backend/AIKingdom/`):** FastAPI service exposing REST endpoints (`/health`, `/agents`, `/tasks`, `/memories`, `/conversations`, `/activity`) backed by PostgreSQL (`localhost:5433`, database `ai_kingdom`).
3. **Autonomous AI Developer (`MAX` via `JARVIS/openjarvis/src/openjarvis/max/`):** Single Level 4 autonomous developer agent (Labrador Retriever) composed of 10 internal capability engines backed by Ollama (`qwen2.5-coder:3b`) and PostgreSQL (`max.*` schema).

## Configuration & Security

- Database connection settings are loaded from environment variables or `d:\AI_KINGDOM\.env` (gitignored; template in `.env.example`).
- No database credentials are hardcoded in Python source files.
- High-risk operations (destructive actions, security-sensitive edits, public deployment, external spending, irreversible operations) require explicit KING approval via `max approvals` / `max approve <id>`.

## Running Tests & Services

```powershell
# Run AI Kingdom backend tests
d:\AI_KINGDOM\JARVIS\openjarvis\.venv\Scripts\python.exe -m pytest d:\AI_KINGDOM\backend\tests -v

# Start AI Kingdom backend API
d:\AI_KINGDOM\JARVIS\openjarvis\.venv\Scripts\uvicorn.exe AIKingdom.app:app --app-dir d:\AI_KINGDOM\backend --host 127.0.0.1 --port 8010
```
