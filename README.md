# AI Kingdom & MAX Autonomous AI Developer

**AI Kingdom** is an Unreal Engine C++ game paired with a FastAPI/PostgreSQL backend and **MAX** (Labrador Retriever) — a dedicated Level 4 Autonomous AI Developer built on OpenJarvis and local Ollama inference (`qwen2.5-coder:3b`).

## Quick Start (Windows)

```powershell
# Start Ollama (D:\Ollama), AI Kingdom Backend (8010), and MAX Web UI (8000 / 5173)
powershell -ExecutionPolicy Bypass -File d:\AI_KINGDOM\scripts\start_max.ps1 -OpenBrowser

# Stop local servers
powershell -ExecutionPolicy Bypass -File d:\AI_KINGDOM\scripts\stop_max.ps1
```

## Dashboards & Endpoints

- **AI Kingdom Royal Command Center:** `http://127.0.0.1:8010/dashboard`
- **MAX Developer Console:** `http://127.0.0.1:8000/v1/max/ui`
- **Web Chat UI:** `http://127.0.0.1:5173`
- **AI Kingdom Backend API:** `http://127.0.0.1:8010/health` (`/world`, `/world/tick`, `/npcs`, `/npcs/seed`, `/npcs/{id}/interact`, `/agents`, `/tasks`, `/stats`, `/memories`, `/conversations`, `/activity`)

## CLI Commands (`d:\AI_KINGDOM\JARVIS\openjarvis`)

```powershell
uv run max status        # DB health, architecture summary, pending approvals
uv run max index         # Index AI Kingdom C++ & Python symbols
uv run max discover      # Discover & queue tasks
uv run max run           # Execute one autonomous cycle
uv run max loop          # Continuous Level 4 autonomous mode
uv run max chat          # Interactive terminal chat with MAX
```

See [docs/architecture.md](docs/architecture.md) for full architecture and Unreal Blueprint integration details.
