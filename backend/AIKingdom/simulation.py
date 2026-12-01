"""Kingdom simulation helpers: starter NPC seeding, time progression, and NPC dialogue."""

from __future__ import annotations

import json
import urllib.request
from typing import Any

_TIME_PHASES = ("Morning", "Afternoon", "Evening", "Night")

STARTER_NPCS: tuple[dict[str, str], ...] = (
    {
        "name": "MAX",
        "role": "Royal AI Architect (Labrador)",
        "mood": "Eager",
        "location": "Royal Workshop",
        "status": "Active",
        "notes": "Autonomous AI Developer maintaining AI Kingdom.",
    },
    {
        "name": "Sir Byte",
        "role": "Captain of the Watch",
        "mood": "Vigilant",
        "location": "North Gatehouse",
        "status": "Active",
        "notes": "Monitors kingdom security and perimeter alerts.",
    },
    {
        "name": "Aria",
        "role": "Royal Archivist",
        "mood": "Focused",
        "location": "Grand Library",
        "status": "Active",
        "notes": "Maintains kingdom lore, decisions, and records.",
    },
    {
        "name": "Lyra",
        "role": "Guild Quartermaster",
        "mood": "Optimistic",
        "location": "Market Square",
        "status": "Active",
        "notes": "Manages treasury trade, supplies, and town prosperity.",
    },
)


def next_world_values(current: dict[str, Any], active_npcs: int, done_tasks: int) -> dict[str, Any]:
    """Compute the next world tick state deterministically."""
    cur_phase = str(current.get("time_of_day", "Morning"))
    idx = _TIME_PHASES.index(cur_phase) if cur_phase in _TIME_PHASES else 0
    next_idx = (idx + 1) % len(_TIME_PHASES)
    next_phase = _TIME_PHASES[next_idx]
    next_day = int(current.get("day", 1)) + (1 if next_idx == 0 else 0)

    prosperity = int(current.get("prosperity", 50))
    treasury = int(current.get("treasury", 1000))

    prosperity_delta = 1 if active_npcs > 0 else 0
    if done_tasks > 0 and next_idx == 0:
        prosperity_delta += 1
    new_prosperity = max(0, min(100, prosperity + prosperity_delta))
    new_treasury = max(0, treasury + (active_npcs * 25) + (done_tasks * 10))
    alert_level = "Peaceful" if new_prosperity >= 40 else "Restless"

    return {
        "day": next_day,
        "time_of_day": next_phase,
        "prosperity": new_prosperity,
        "treasury": new_treasury,
        "alert_level": alert_level,
    }


def generate_npc_reply(
    npc: dict[str, Any], world: dict[str, Any], player_message: str
) -> str:
    """Produce a grounded in-world NPC reply reflecting current kingdom state."""
    name = npc.get("name", "Citizen")
    role = npc.get("role", "Resident")
    mood = npc.get("mood", "Neutral")
    location = npc.get("location", "Town Square")
    day = world.get("day", 1)
    phase = world.get("time_of_day", "Morning")
    prosperity = world.get("prosperity", 50)
    treasury = world.get("treasury", 1000)

    msg_lower = player_message.lower()
    if any(w in msg_lower for w in ("status", "report", "how", "kingdom", "news")):
        return (
            f"[{name} — {role} at {location}, {mood}] "
            f"Day {day} ({phase}): Prosperity stands at {prosperity}% with "
            f"{treasury} gold in the treasury. All duties proceed smoothly, Your Majesty."
        )
    if any(w in msg_lower for w in ("task", "work", "build", "quest", "help")):
        return (
            f"[{name} — {role}] Ready at {location}! "
            "Assign a task on the Royal Board and I shall see it done."
        )
    return (
        f"[{name} — {role} at {location}] Greetings, Your Majesty! "
        f"I heard your words ('{player_message.strip()[:80]}') and stand ready."
    )


def generate_ai_npc_reply(
    npc: dict[str, Any],
    world: dict[str, Any],
    player_message: str,
    *,
    max_api_url: str = "http://127.0.0.1:8000/v1/max/ask",
    timeout_seconds: float = 25.0,
) -> tuple[str, str]:
    """Try MAX local AI for dynamic in-character NPC dialogue, falling back cleanly."""
    prompt = (
        f"Roleplay strictly as {npc.get('name')} ({npc.get('role')}) in AI Kingdom. "
        f"Location: {npc.get('location')}. Mood: {npc.get('mood')}. "
        f"Day {world.get('day')} ({world.get('time_of_day')}), Prosperity {world.get('prosperity')}%, "
        f"Treasury {world.get('treasury')} gold. "
        f"Reply in 1-2 short in-character sentences to the KING: {player_message}"
    )
    req = urllib.request.Request(
        max_api_url,
        data=json.dumps({"prompt": prompt}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            text = str(payload.get("response") or "").strip()
            if text:
                return text, "max_llm"
    except Exception:
        pass
    return generate_npc_reply(npc, world, player_message), "rule_fallback"
