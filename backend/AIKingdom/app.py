"""FastAPI application for the AI Kingdom game & agent backend."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from AIKingdom.db import KingdomDatabase

_KINGDOM_DASHBOARD_HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI Kingdom — Royal Command Center</title>
<style>
  :root {
    --bg-deep: #09070c;
    --bg-shell: rgba(16, 13, 21, 0.78);
    --bg-rail: rgba(12, 10, 16, 0.86);
    --card-bg: rgba(20, 16, 26, 0.68);
    --card-bg-alt: rgba(28, 22, 36, 0.56);
    --border-glass: rgba(255, 255, 255, 0.13);
    --text-main: #f6f3fa;
    --text-muted: #9e95ad;
  }
  * { box-sizing: border-box; }
  html, body {
    margin: 0;
    min-height: 100vh;
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Segoe UI", system-ui, sans-serif;
    color: var(--text-main);
    background:
      radial-gradient(900px 520px at 14% 8%, rgba(168, 108, 172, 0.24), transparent 60%),
      radial-gradient(760px 460px at 88% 18%, rgba(88, 118, 224, 0.18), transparent 60%),
      radial-gradient(780px 520px at 54% 92%, rgba(154, 92, 146, 0.22), transparent 62%),
      linear-gradient(155deg, #07050a 0%, #100b16 48%, #09070d 100%);
    background-attachment: fixed;
    padding: 20px 20px 96px;
    -webkit-font-smoothing: antialiased;
  }
  .app-frame {
    max-width: 1420px;
    margin: 0 auto;
    border-radius: 28px;
    background: linear-gradient(160deg, rgba(255,255,255,0.08), rgba(255,255,255,0.02));
    padding: 10px;
    border: 1px solid rgba(255,255,255,0.16);
    box-shadow: 0 32px 90px rgba(0,0,0,0.72), inset 0 1px 1px rgba(255,255,255,0.28);
    backdrop-filter: blur(26px) saturate(150%);
  }
  .app-shell {
    display: grid;
    grid-template-columns: 236px 1fr;
    gap: 16px;
    background: var(--bg-shell);
    border-radius: 22px;
    padding: 16px;
    border: 1px solid rgba(255,255,255,0.08);
    min-height: calc(100vh - 140px);
  }
  .sidebar {
    background: var(--bg-rail);
    border: 1px solid var(--border-glass);
    border-radius: 18px;
    padding: 18px 14px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.12);
  }
  .brand {
    display: flex; align-items: center; gap: 10px;
    padding: 6px 10px 20px; font-weight: 700; font-size: 16px;
  }
  .brand-orb {
    width: 30px; height: 30px; border-radius: 10px; display: grid; place-items: center;
    background: linear-gradient(135deg, rgba(251,191,36,0.5), rgba(183,132,183,0.45));
    border: 1px solid rgba(255,255,255,0.38);
    box-shadow: 0 6px 16px rgba(251,191,36,0.24), inset 0 1px 2px rgba(255,255,255,0.65);
  }
  .nav-group { display: flex; flex-direction: column; gap: 6px; }
  .nav-btn {
    display: flex; align-items: center; gap: 11px; width: 100%;
    padding: 11px 14px; border-radius: 14px; border: 1px solid transparent;
    background: transparent; color: var(--text-muted); font-size: 13.5px; font-weight: 500;
    cursor: pointer; text-align: left; text-decoration: none; transition: all .2s ease;
  }
  .nav-btn:hover { color: #fff; background: rgba(255,255,255,0.06); border-color: rgba(255,255,255,0.12); }
  .nav-btn.active {
    color: #fff;
    background: linear-gradient(95deg, rgba(183, 132, 183, 0.34), rgba(52, 40, 62, 0.35));
    border: 1px solid rgba(255,255,255,0.28);
    box-shadow: 0 10px 24px rgba(168,108,172,0.25), inset 0 1.5px 2px rgba(255,255,255,0.45);
  }
  .nav-btn svg { width: 17px; height: 17px; flex-shrink: 0; }

  .main { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
  .header { display: flex; justify-content: space-between; align-items: center; gap: 14px; flex-wrap: wrap; padding: 4px 6px; }
  .greeting h1 { margin: 0; font-size: 26px; font-weight: 600; letter-spacing: -0.4px; }
  .greeting h1 span {
    background: linear-gradient(110deg, #fde68a 0%, #d8b4fe 55%, #93c5fd 100%);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
  }
  .greeting p { margin: 4px 0 0; font-size: 13px; color: var(--text-muted); display: flex; align-items: center; gap: 8px; }
  .status-dot { width: 8px; height: 8px; border-radius: 50%; background: #34d399; box-shadow: 0 0 10px #34d399; display: inline-block; }
  .header-right { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }

  .lg-btn, .lg-icon-btn {
    position: relative; overflow: hidden; display: inline-flex; align-items: center; justify-content: center;
    gap: 8px; border-radius: 999px; border: 1px solid rgba(255,255,255,0.34); color: #fff;
    font-weight: 500; cursor: pointer; text-decoration: none; backdrop-filter: blur(18px) saturate(175%);
    transition: transform .18s ease, box-shadow .22s ease, border-color .18s ease;
    box-shadow: 0 10px 24px rgba(0,0,0,0.48), inset 0 2px 2px rgba(255,255,255,0.56), inset 0 -3px 6px rgba(0,0,0,0.52);
  }
  .lg-btn::before, .lg-icon-btn::before {
    content: ""; position: absolute; left: 10%; right: 10%; top: 2px; height: 44%; border-radius: 999px;
    background: linear-gradient(180deg, rgba(255,255,255,0.42), rgba(255,255,255,0)); pointer-events: none;
  }
  .lg-btn:hover, .lg-icon-btn:hover { transform: translateY(-1.5px); border-color: rgba(255,255,255,0.58); }
  .lg-btn { padding: 10px 18px; font-size: 13px; }
  .lg-btn.sm { padding: 6px 13px; font-size: 12px; }
  .lg-icon-btn { width: 40px; height: 40px; padding: 0; background: linear-gradient(160deg, rgba(255,255,255,0.16), rgba(14,16,26,0.72)); }
  .lg-obsidian { background: linear-gradient(145deg, rgba(44,34,62,0.72), rgba(10,9,16,0.92)); box-shadow: 0 12px 28px rgba(139,92,246,0.26), inset 0 2px 3px rgba(255,255,255,0.55), inset 0 -3px 6px rgba(0,0,0,0.65); }
  .lg-amber { background: linear-gradient(135deg, rgba(251,191,36,0.55), rgba(180,83,9,0.72)); box-shadow: 0 12px 26px rgba(245,158,11,0.36), inset 0 2px 3px rgba(255,255,255,0.62), inset 0 -3px 6px rgba(0,0,0,0.45); }
  .lg-plum { background: linear-gradient(135deg, rgba(214,134,186,0.62), rgba(118,56,128,0.65)); box-shadow: 0 12px 28px rgba(183,132,183,0.35), inset 0 2px 3px rgba(255,255,255,0.62), inset 0 -3px 6px rgba(0,0,0,0.45); }
  .lg-emerald { background: linear-gradient(145deg, rgba(52,211,153,0.42), rgba(14,48,36,0.82)); box-shadow: 0 10px 24px rgba(52,211,153,0.35), inset 0 2px 2px rgba(255,255,255,0.56), inset 0 -3px 6px rgba(0,0,0,0.48); }
  .lg-cyan { background: linear-gradient(145deg, rgba(56,189,248,0.42), rgba(12,32,64,0.82)); box-shadow: 0 12px 26px rgba(56,189,248,0.35), inset 0 2px 3px rgba(255,255,255,0.58), inset 0 -3px 6px rgba(0,0,0,0.5); }

  .lg-switch {
    display: inline-flex; align-items: center; gap: 10px;
    padding: 5px 7px 5px 14px; border-radius: 999px;
    border: 1px solid rgba(255,255,255,0.28);
    background: linear-gradient(155deg, rgba(30,28,44,0.84), rgba(10,10,16,0.92));
    box-shadow: inset 0 2px 3px rgba(255,255,255,0.34), 0 8px 20px rgba(37,99,235,0.22);
    cursor: pointer; font-size: 12.5px; color: #fff;
  }
  .lg-switch input { display: none; }
  .switch-track {
    width: 44px; height: 22px; border-radius: 999px;
    background: linear-gradient(90deg, rgba(59,130,246,0.65), rgba(168,85,247,0.72));
    border: 1px solid rgba(255,255,255,0.32); position: relative; transition: all .22s ease;
  }
  .switch-knob {
    position: absolute; top: 2px; left: 22px; width: 16px; height: 16px; border-radius: 50%;
    background: #fff; transition: left .22s ease;
  }
  .lg-switch input:not(:checked) + .switch-track { background: rgba(255,255,255,0.14); }
  .lg-switch input:not(:checked) + .switch-track .switch-knob { left: 2px; }

  .sovereign-chip {
    display: flex; align-items: center; gap: 10px;
    padding: 5px 14px 5px 6px; border-radius: 999px;
    border: 1px solid var(--border-glass); background: rgba(255,255,255,0.05);
  }
  .crown-avatar {
    width: 30px; height: 30px; border-radius: 50%; display: grid; place-items: center;
    background: linear-gradient(135deg, #fde68a, #b784b7); color: #120b18; font-weight: 800; font-size: 13px;
  }
  .sovereign-meta b { display: block; font-size: 12.5px; }
  .sovereign-meta small { display: block; font-size: 11px; color: var(--text-muted); }

  .controls-bar { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; padding: 0 4px; }
  .glass-tabs {
    display: inline-flex; align-items: center; gap: 4px; padding: 4px; border-radius: 999px;
    background: rgba(14,11,19,0.78); border: 1px solid rgba(255,255,255,0.16);
  }
  .tab-pill {
    border: 1px solid transparent; background: transparent; color: var(--text-muted);
    padding: 7px 16px; border-radius: 999px; font-size: 12.5px; font-weight: 500; cursor: pointer;
  }
  .tab-pill.active {
    color: #fff; background: linear-gradient(145deg, rgba(183,132,183,0.52), rgba(74,52,86,0.65));
    border-color: rgba(255,255,255,0.34); box-shadow: inset 0 1.5px 2px rgba(255,255,255,0.52);
  }

  .npc-bar {
    display: flex; align-items: center; gap: 8px; flex: 0 1 540px; padding: 4px 5px 4px 12px;
    border-radius: 999px; background: linear-gradient(155deg, rgba(255,255,255,0.12), rgba(14,12,20,0.78));
    border: 1px solid rgba(255,255,255,0.28); backdrop-filter: blur(18px);
  }
  .npc-bar select, .npc-bar input {
    border: none; outline: none; background: transparent; color: #fff; font-size: 13px;
  }
  .npc-bar select option { background: #14101c; color: #fff; }
  .npc-bar input { flex: 1; min-width: 120px; }

  .bento-top { display: grid; grid-template-columns: 1.02fr 1.25fr 1.28fr; gap: 14px; }
  .stack-col { display: flex; flex-direction: column; gap: 14px; }
  .glass-card {
    border-radius: 20px; padding: 16px 18px; background: var(--card-bg);
    border: 1px solid var(--border-glass);
    box-shadow: 0 14px 32px rgba(0,0,0,0.38), inset 0 1px 0 rgba(255,255,255,0.16);
    backdrop-filter: blur(20px) saturate(140%);
  }
  .glass-card.featured {
    background: radial-gradient(280px 180px at 50% 108%, rgba(251,191,36,0.28), transparent 72%), rgba(22,16,29,0.78);
    border-color: rgba(255,255,255,0.22);
  }
  .card-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 12px; }
  .card-head h2 { margin: 0; font-size: 14.5px; font-weight: 600; color: #f4effa; }
  .hero-stat { font-size: 32px; font-weight: 700; letter-spacing: -0.8px; margin: 4px 0 6px; }
  .sub-note { font-size: 12.5px; color: var(--text-muted); line-height: 1.45; }

  .list-rows { display: flex; flex-direction: column; gap: 9px; max-height: 245px; overflow-y: auto; }
  .list-row {
    display: flex; justify-content: space-between; align-items: center; gap: 10px;
    padding: 8px 10px; border-radius: 12px; background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.06);
  }
  .row-left { display: flex; align-items: center; gap: 10px; min-width: 0; }
  .row-icon {
    width: 30px; height: 30px; border-radius: 10px; display: grid; place-items: center; flex-shrink: 0;
    background: rgba(183,132,183,0.16); border: 1px solid rgba(255,255,255,0.16); font-size: 12px; font-weight: 700;
  }
  .row-title { font-size: 13px; font-weight: 600; }
  .row-sub { font-size: 11px; color: var(--text-muted); }
  .row-right { text-align: right; flex-shrink: 0; }
  .row-val { font-size: 12.5px; font-weight: 600; }
  .row-delta { font-size: 11px; color: #34d399; }

  .mini-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .mini-tile {
    border-radius: 14px; padding: 12px; background: var(--card-bg-alt);
    border: 1px solid rgba(255,255,255,0.1); box-shadow: inset 0 1px 0 rgba(255,255,255,0.14);
    display: flex; flex-direction: column; justify-content: space-between; min-height: 104px;
  }
  .mini-val { font-size: 19px; font-weight: 700; }
  .mini-tag { font-size: 11.5px; color: #34d399; margin-top: 2px; }
  .mini-foot { display: flex; justify-content: space-between; font-size: 11px; color: var(--text-muted); margin-top: 10px; }

  .bento-bottom { display: grid; grid-template-columns: 1.25fr 1fr; gap: 14px; }
  .inline-form { display: flex; gap: 8px; margin-bottom: 10px; }
  .glass-input {
    flex: 1; padding: 9px 14px; border-radius: 999px;
    border: 1px solid rgba(255,255,255,0.2); background: rgba(8,7,13,0.72); color: #fff; font-size: 12.5px; outline: none;
  }
  .badge-pill {
    display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 10.5px; font-weight: 600;
    background: rgba(183,132,183,0.2); border: 1px solid rgba(255,255,255,0.16); color: #f3e8ff;
  }
  .reply-banner {
    padding: 10px 14px; border-radius: 14px; background: rgba(10,8,16,0.75);
    border: 1px solid rgba(255,255,255,0.14); font-size: 12.5px; color: #fde68a; white-space: pre-wrap; display: none;
  }

  .liquid-dock-wrap { position: fixed; left: 50%; bottom: 18px; transform: translateX(-50%); z-index: 40; }
  .liquid-dock {
    position: relative; display: flex; align-items: center; gap: 8px; padding: 7px 10px; border-radius: 999px;
    background: linear-gradient(180deg, rgba(255,255,255,0.24) 0%, rgba(255,255,255,0.08) 52%, rgba(160,185,220,0.16) 100%);
    border: 1px solid rgba(255,255,255,0.48); backdrop-filter: blur(26px) saturate(190%);
    box-shadow: 0 18px 42px rgba(0,0,0,0.58), inset 0 2px 3px rgba(255,255,255,0.75), inset 0 -3px 6px rgba(0,0,0,0.32);
  }
  .liquid-dock::before {
    content: ""; position: absolute; left: 24px; right: 24px; top: 2px; height: 38%; border-radius: 999px;
    background: linear-gradient(180deg, rgba(255,255,255,0.48), rgba(255,255,255,0)); pointer-events: none;
  }
  .dock-item {
    display: inline-flex; flex-direction: column; align-items: center; gap: 3px;
    padding: 6px 18px; border-radius: 999px; border: none; background: transparent;
    color: #f8fafc; font-size: 11px; font-weight: 600; cursor: pointer; text-decoration: none;
  }
  .dock-item.active, .dock-item:hover { background: rgba(255,255,255,0.22); box-shadow: inset 0 1px 2px rgba(255,255,255,0.55); }
  .dock-item svg { width: 18px; height: 18px; }

  @media (max-width: 1120px) {
    .app-shell { grid-template-columns: 1fr; }
    .sidebar { flex-direction: row; flex-wrap: wrap; }
    .nav-group { flex-direction: row; flex-wrap: wrap; }
    .bento-top, .bento-bottom { grid-template-columns: 1fr; }
  }
</style>
</head>
<body>

<div class="app-frame">
  <div class="app-shell">
    <aside class="sidebar">
      <div>
        <div class="brand">
          <div class="brand-orb">
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="white" stroke-width="2"><path d="M4 19h16M5 15l3-7 4 4 4-4 3 7H5z"/></svg>
          </div>
          <span>AI Kingdom</span>
        </div>
        <div class="nav-group">
          <button class="nav-btn active">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>
            Royal Overview
          </button>
          <button class="nav-btn" onclick="postJson('/world/tick', {})">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="5"/><path d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42"/></svg>
            Advance World Tick
          </button>
          <button class="nav-btn" onclick="postJson('/npcs/seed', {})">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 00-3-3.87M16 3.13a4 4 0 010 7.75"/></svg>
            Starter NPCs
          </button>
          <button class="nav-btn" onclick="document.getElementById('royalTasksCard').scrollIntoView({behavior:'smooth'})">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="4" width="18" height="16" rx="3"/><path d="M8 9h8M8 13h5"/></svg>
            Royal Task Board
          </button>
        </div>
      </div>

      <div class="nav-group" style="padding-top:16px; border-top:1px solid rgba(255,255,255,0.08);">
        <a class="nav-btn" href="http://127.0.0.1:8000/v1/max/ui" target="_blank">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 3l2.6 5.3L20 9.2l-4 3.9.9 5.5L12 16l-4.9 2.6.9-5.5-4-3.9 5.4-.9L12 3z"/></svg>
          MAX Dev Console
        </a>
      </div>
    </aside>

    <main class="main">
      <header class="header">
        <div class="greeting">
          <h1>AI Kingdom — <span>Royal Command Center</span></h1>
          <p><span class="status-dot"></span> <span id="kingdomSub">Synchronizing live PostgreSQL kingdom simulation...</span></p>
        </div>

        <div class="header-right">
          <label class="lg-switch" title="Route NPC conversations through MAX local Ollama AI">
            <span>MAX Local AI</span>
            <input type="checkbox" id="npcUseAi">
            <span class="switch-track"><span class="switch-knob"></span></span>
          </label>
          <button class="lg-icon-btn" onclick="refreshAll()" title="Refresh Kingdom State">
            <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="white" stroke-width="2"><path d="M23 4v6h-6"/><path d="M1 20v-6h6"/><path d="M3.51 9a9 9 0 0114.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0020.49 15"/></svg>
          </button>
          <div class="sovereign-chip">
            <div class="crown-avatar">K</div>
            <div class="sovereign-meta">
              <b>KING Sovereign</b>
              <small>Royal Command · UE5 Bridge</small>
            </div>
          </div>
        </div>
      </header>

      <div class="controls-bar">
        <div class="glass-tabs">
          <button class="tab-pill active">World State</button>
          <button class="tab-pill" onclick="postJson('/world/tick', {})">Tick Simulation</button>
          <button class="tab-pill" onclick="postJson('/npcs/seed', {})">Seed Citizens</button>
        </div>

        <div class="npc-bar">
          <select id="npcSelect"></select>
          <input id="npcMsg" placeholder="Speak to selected advisor or citizen..." onkeydown="if(event.key==='Enter') talkNpc()">
          <button class="lg-btn sm lg-plum" onclick="talkNpc()">Speak</button>
        </div>
      </div>

      <div id="npcReply" class="reply-banner"></div>

      <section class="bento-top">
        <div class="stack-col">
          <div class="glass-card">
            <div class="card-head">
              <h2>Royal Treasury</h2>
              <span class="badge-pill" id="alertPill">Peaceful</span>
            </div>
            <div class="hero-stat" id="treasuryHero">1,000 gold</div>
            <div class="sub-note" id="worldSubNote">Day 1 · Morning · Prosperity 50%</div>
          </div>

          <div class="glass-card featured">
            <div class="card-head">
              <h2>Kingdom Simulation</h2>
              <span class="badge-pill">Unreal + FastAPI</span>
            </div>
            <p class="sub-note" style="margin-top:0; margin-bottom:14px;">
              Advance time phases across Morning, Afternoon, Evening, and Night or populate AI Kingdom starter advisors.
            </p>
            <div style="display:flex; flex-wrap:wrap; gap:8px;">
              <button class="lg-btn lg-amber" onclick="postJson('/world/tick', {})">Advance Time (Tick)</button>
              <button class="lg-btn lg-emerald" onclick="postJson('/npcs/seed', {})">Seed Starter NPCs</button>
            </div>
          </div>
        </div>

        <div class="glass-card">
          <div class="card-head">
            <h2>Citizens & Royal Advisors</h2>
            <span class="badge-pill" id="npcCountBadge">0 NPCs</span>
          </div>
          <div id="npcsBox" class="list-rows">Loading NPCs...</div>
        </div>

        <div class="glass-card">
          <div class="card-head">
            <h2>Kingdom Telemetry</h2>
            <a class="lg-btn sm lg-obsidian" href="http://127.0.0.1:8000/v1/max/ui" target="_blank">Open MAX</a>
          </div>
          <div class="mini-grid">
            <div class="mini-tile">
              <div>
                <div class="mini-val" id="prosperityTile">50%</div>
                <div class="mini-tag" id="dayTile">Day 1</div>
              </div>
              <div class="mini-foot"><span>Prosperity</span><span id="phaseTile">Morning</span></div>
            </div>
            <div class="mini-tile">
              <div>
                <div class="mini-val" id="agentsTile">1</div>
                <div class="mini-tag">Active AI</div>
              </div>
              <div class="mini-foot"><span>Registered Agents</span><span>MAX Ready</span></div>
            </div>
            <div class="mini-tile">
              <div>
                <div class="mini-val" id="memoriesTile">0</div>
                <div class="mini-tag">PG Logs</div>
              </div>
              <div class="mini-foot"><span>Shared Memory</span><span>PostgreSQL</span></div>
            </div>
            <div class="mini-tile">
              <div>
                <div class="mini-val" id="convTile">0</div>
                <div class="mini-tag">Dialogues</div>
              </div>
              <div class="mini-foot"><span>Conversations</span><span>Live Bridge</span></div>
            </div>
          </div>
        </div>
      </section>

      <section class="bento-bottom">
        <div class="glass-card">
          <div class="card-head">
            <h2>Prosperity & Cycle Trajectory</h2>
            <span class="badge-pill">Live Snapshot</span>
          </div>
          <div style="height:175px;">
            <svg viewBox="0 0 600 170" preserveAspectRatio="none" style="width:100%; height:100%;">
              <defs>
                <linearGradient id="goldArea" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stop-color="#fbbf24" stop-opacity="0.38"/>
                  <stop offset="100%" stop-color="#fbbf24" stop-opacity="0.0"/>
                </linearGradient>
              </defs>
              <g stroke="rgba(255,255,255,0.06)">
                <line x1="0" y1="40" x2="600" y2="40"/>
                <line x1="0" y1="90" x2="600" y2="90"/>
                <line x1="0" y1="140" x2="600" y2="140"/>
              </g>
              <path d="M 0,130 C 100,115 160,82 260,88 C 360,94 430,44 600,36 L 600,170 L 0,170 Z" fill="url(#goldArea)"/>
              <path d="M 0,130 C 100,115 160,82 260,88 C 360,94 430,44 600,36" fill="none" stroke="#fde68a" stroke-width="2.6"/>
            </svg>
          </div>
          <pre id="worldBox" style="margin:8px 0 0; font-size:11.5px; color:#d8cce6; background:rgba(7,5,11,0.62); border-radius:12px; padding:10px; white-space:pre-wrap;">Loading...</pre>
        </div>

        <div class="glass-card" id="royalTasksCard">
          <div class="card-head">
            <h2>Royal Task Board</h2>
            <span class="badge-pill" id="royalTaskCount">0 tasks</span>
          </div>
          <div class="inline-form">
            <input class="glass-input" id="taskTitle" placeholder="New royal task title...">
            <button class="lg-btn sm lg-cyan" onclick="addTask()">Create Task</button>
          </div>
          <div id="tasksBox" class="list-rows" style="max-height:220px;">Loading...</div>
        </div>
      </section>
    </main>
  </div>
</div>

<div class="liquid-dock-wrap">
  <nav class="liquid-dock" aria-label="AI Kingdom Quick Dock">
    <button class="dock-item active" onclick="refreshAll()">
      <svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 3l9 8h-3v9h-5v-6h-2v6H6v-9H3l9-8z"/></svg>
      <span>Kingdom</span>
    </button>
    <button class="dock-item" onclick="postJson('/world/tick', {})">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="5"/><path d="M12 2v2M12 20v2M4 12H2M22 12h-2"/></svg>
      <span>Tick</span>
    </button>
    <button class="dock-item" onclick="postJson('/npcs/seed', {})">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="9" cy="7" r="4"/><path d="M3 21v-2a4 4 0 014-4h4a4 4 0 014 4v2"/></svg>
      <span>Seed NPCs</span>
    </button>
    <a class="dock-item" href="http://127.0.0.1:8000/v1/max/ui" target="_blank">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3l2.6 5.3L20 9.2l-4 3.9.9 5.5L12 16l-4.9 2.6.9-5.5-4-3.9 5.4-.9L12 3z"/></svg>
      <span>MAX UI</span>
    </a>
  </nav>
</div>

<script>
async function api(url, opts) { const r = await fetch(url, opts); return r.json(); }
async function postJson(url, body) {
  await api(url, {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)});
  await refreshAll();
}
async function talkNpc() {
  const id = document.getElementById('npcSelect').value;
  const message = document.getElementById('npcMsg').value.trim();
  const use_ai = document.getElementById('npcUseAi').checked;
  if (!id || !message) return;
  const replyBox = document.getElementById('npcReply');
  replyBox.style.display = 'block';
  replyBox.textContent = use_ai ? 'NPC thinking via MAX...' : 'Speaking...';
  const res = await api(`/npcs/${id}/interact`, {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({message, use_ai})});
  replyBox.textContent = res.reply || JSON.stringify(res);
  await refreshAll();
}
async function addTask() {
  const el = document.getElementById('taskTitle');
  const title = el.value.trim();
  if (!title) return;
  await postJson('/tasks', {title, description: 'Created from Royal Command Center'});
  el.value = '';
}
async function refreshAll() {
  const [w, s, n, t] = await Promise.all([api('/world'), api('/stats'), api('/npcs'), api('/tasks')]);
  document.getElementById('treasuryHero').textContent = `${Number(w.treasury || 0).toLocaleString()} gold`;
  document.getElementById('alertPill').textContent = w.alert_level || 'Peaceful';
  document.getElementById('worldSubNote').textContent = `Day ${w.day} · ${w.time_of_day} · Prosperity ${w.prosperity}%`;
  document.getElementById('kingdomSub').textContent = `${w.kingdom_name} live · Agents ${s.agents} · Tasks ${s.tasks} · Memories ${s.memories}`;
  document.getElementById('prosperityTile').textContent = `${w.prosperity}%`;
  document.getElementById('dayTile').textContent = `Day ${w.day}`;
  document.getElementById('phaseTile').textContent = w.time_of_day;
  document.getElementById('agentsTile').textContent = s.agents;
  document.getElementById('memoriesTile').textContent = s.memories;
  document.getElementById('convTile').textContent = s.conversations;
  document.getElementById('worldBox').textContent =
    `Kingdom: ${w.kingdom_name} | Day ${w.day} (${w.time_of_day}) | Prosperity: ${w.prosperity}% | Treasury: ${w.treasury} gold | Alert: ${w.alert_level}`;

  document.getElementById('npcCountBadge').textContent = `${n.count || 0} NPCs`;
  document.getElementById('npcsBox').innerHTML = n.count ? n.npcs.map(x => `
    <div class="list-row">
      <div class="row-left">
        <div class="row-icon">${(x.name || 'N').slice(0,2).toUpperCase()}</div>
        <div><div class="row-title">${x.name} — ${x.role}</div><div class="row-sub">${x.location} · ${x.status}</div></div>
      </div>
      <div class="row-right"><div class="row-val">${x.mood}</div><div class="row-delta">Online</div></div>
    </div>`).join('') : '<div class="sub-note">No NPCs yet. Click "Seed Starter NPCs".</div>';

  const sel = document.getElementById('npcSelect');
  const prev = sel.value;
  sel.innerHTML = (n.npcs || []).map(x => `<option value="${x.id}">${x.name} (${x.role})</option>`).join('');
  if (prev) sel.value = prev;

  const list = t.tasks || [];
  document.getElementById('royalTaskCount').textContent = `${list.length} tasks`;
  document.getElementById('tasksBox').innerHTML = list.slice(0, 12).map(x => `
    <div class="list-row">
      <div class="row-left">
        <div class="row-icon">#${x.id}</div>
        <div><div class="row-title">${x.title}</div><div class="row-sub"><span class="badge-pill">${x.status}</span></div></div>
      </div>
    </div>`).join('') || '<div class="sub-note">No royal tasks queued yet.</div>';
}
refreshAll();
</script>
</body>
</html>"""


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


class UpdateWorldPayload(BaseModel):
    kingdom_name: str | None = None
    day: int | None = None
    time_of_day: str | None = None
    prosperity: int | None = None
    treasury: int | None = None
    alert_level: str | None = None


class UpsertNpcPayload(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    role: str = Field(..., min_length=1, max_length=100)
    mood: str = "Neutral"
    location: str = "Town Square"
    status: str = "Active"
    notes: str = ""


class UpdateNpcPayload(BaseModel):
    mood: str | None = None
    location: str | None = None
    status: str | None = None
    notes: str | None = None


class NpcInteractPayload(BaseModel):
    message: str = Field(..., min_length=1)
    use_ai: bool = False


def create_app(db: KingdomDatabase | None = None) -> FastAPI:
    """Create the AI Kingdom FastAPI application."""
    repo = db or KingdomDatabase()
    app = FastAPI(title="AI Kingdom Backend", version="0.1.0")
    app.state.db = repo

    @app.get("/dashboard", response_class=HTMLResponse)
    def dashboard() -> HTMLResponse:
        return HTMLResponse(_KINGDOM_DASHBOARD_HTML)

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

    @app.get("/memories/search")
    def search_memories(q: str = "", agent_id: int = 1, limit: int = 25) -> dict[str, Any]:
        items = repo.search_memories(q, agent_id=agent_id, limit=limit)
        return {"memories": items, "count": len(items), "query": q}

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

    @app.get("/world")
    def get_world() -> dict[str, Any]:
        return repo.get_world_state()

    @app.put("/world")
    def put_world(payload: UpdateWorldPayload) -> dict[str, Any]:
        return repo.update_world_state(
            kingdom_name=payload.kingdom_name,
            day=payload.day,
            time_of_day=payload.time_of_day,
            prosperity=payload.prosperity,
            treasury=payload.treasury,
            alert_level=payload.alert_level,
        )

    @app.get("/npcs")
    def get_npcs(limit: int = 100) -> dict[str, Any]:
        items = repo.list_npcs(limit=limit)
        return {"npcs": items, "count": len(items)}

    @app.post("/npcs", status_code=201)
    def post_npc(payload: UpsertNpcPayload) -> dict[str, Any]:
        return repo.upsert_npc(
            name=payload.name,
            role=payload.role,
            mood=payload.mood,
            location=payload.location,
            status=payload.status,
            notes=payload.notes,
        )

    @app.patch("/npcs/{npc_id}")
    def patch_npc(npc_id: int, payload: UpdateNpcPayload) -> dict[str, Any]:
        updated = repo.update_npc(
            npc_id,
            mood=payload.mood,
            location=payload.location,
            status=payload.status,
            notes=payload.notes,
        )
        if not updated:
            raise HTTPException(status_code=404, detail=f"NPC #{npc_id} not found")
        return updated

    @app.post("/world/tick")
    def post_world_tick() -> dict[str, Any]:
        return repo.advance_world_tick()

    @app.post("/npcs/seed", status_code=201)
    def post_seed_npcs() -> dict[str, Any]:
        seeded = repo.seed_starter_npcs()
        return {"npcs": seeded, "count": len(seeded)}

    @app.post("/npcs/{npc_id}/interact")
    def post_npc_interact(npc_id: int, payload: NpcInteractPayload) -> dict[str, Any]:
        res = repo.interact_with_npc(npc_id, payload.message, use_ai=payload.use_ai)
        if not res:
            raise HTTPException(status_code=404, detail=f"NPC #{npc_id} not found")
        return res

    return app


app = create_app()
