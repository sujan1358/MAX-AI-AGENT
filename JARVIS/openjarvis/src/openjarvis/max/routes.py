"""FastAPI endpoints for MAX (AI Kingdom Autonomous AI Developer)."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from openjarvis.max.agent import MaxAgent

router = APIRouter(prefix="/v1/max", tags=["max"])

_DASHBOARD_HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>MAX — AI Kingdom Developer Console</title>
<style>
  :root {
    --bg-deep: #09070c;
    --bg-shell: rgba(16, 13, 21, 0.78);
    --bg-rail: rgba(12, 10, 16, 0.86);
    --card-bg: rgba(20, 16, 26, 0.68);
    --card-bg-alt: rgba(28, 22, 36, 0.56);
    --border-glass: rgba(255, 255, 255, 0.13);
    --border-strong: rgba(255, 255, 255, 0.26);
    --text-main: #f6f3fa;
    --text-muted: #9e95ad;
    --plum: #b784b7;
    --plum-glow: rgba(183, 132, 183, 0.36);
    --cyan-glow: rgba(56, 189, 248, 0.42);
    --amber-glow: rgba(251, 146, 60, 0.44);
    --emerald-glow: rgba(52, 211, 153, 0.42);
    --rose-glow: rgba(244, 63, 94, 0.45);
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

  /* Outer Frosted Bezel Frame (inspired by reference layout) */
  .app-frame {
    max-width: 1420px;
    margin: 0 auto;
    border-radius: 28px;
    background: linear-gradient(160deg, rgba(255,255,255,0.08), rgba(255,255,255,0.02));
    padding: 10px;
    border: 1px solid rgba(255,255,255,0.16);
    box-shadow:
      0 32px 90px rgba(0, 0, 0, 0.72),
      inset 0 1px 1px rgba(255, 255, 255, 0.28);
    backdrop-filter: blur(26px) saturate(150%);
  }
  .app-shell {
    display: grid;
    grid-template-columns: 236px 1fr;
    gap: 16px;
    background: var(--bg-shell);
    border-radius: 22px;
    padding: 16px;
    border: 1px solid rgba(255, 255, 255, 0.08);
    min-height: calc(100vh - 140px);
  }

  /* Left Navigation Rail */
  .sidebar {
    background: var(--bg-rail);
    border: 1px solid var(--border-glass);
    border-radius: 18px;
    padding: 18px 14px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.12);
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 6px 10px 20px;
    font-weight: 700;
    font-size: 16px;
    letter-spacing: 0.3px;
  }
  .brand-orb {
    width: 30px; height: 30px;
    border-radius: 10px;
    display: grid; place-items: center;
    background: linear-gradient(135deg, rgba(212,163,219,0.45), rgba(56,189,248,0.28));
    border: 1px solid rgba(255,255,255,0.35);
    box-shadow: 0 6px 16px rgba(183,132,183,0.3), inset 0 1px 2px rgba(255,255,255,0.65);
  }
  .nav-group { display: flex; flex-direction: column; gap: 6px; }
  .nav-btn {
    position: relative;
    display: flex;
    align-items: center;
    gap: 11px;
    width: 100%;
    padding: 11px 14px;
    border-radius: 14px;
    border: 1px solid transparent;
    background: transparent;
    color: var(--text-muted);
    font-size: 13.5px;
    font-weight: 500;
    cursor: pointer;
    text-align: left;
    text-decoration: none;
    transition: all .22s cubic-bezier(.22,1,.36,1);
  }
  .nav-btn:hover {
    color: var(--text-main);
    background: rgba(255,255,255,0.06);
    border-color: rgba(255,255,255,0.12);
  }
  .nav-btn.active {
    color: #fff;
    background: linear-gradient(95deg, rgba(183, 132, 183, 0.34), rgba(52, 40, 62, 0.35));
    border: 1px solid rgba(255, 255, 255, 0.28);
    box-shadow:
      0 10px 24px rgba(168, 108, 172, 0.25),
      inset 0 1.5px 2px rgba(255, 255, 255, 0.45),
      inset 0 -2px 6px rgba(0, 0, 0, 0.35);
  }
  .nav-btn svg { width: 17px; height: 17px; flex-shrink: 0; opacity: 0.9; }

  /* Main Content Area */
  .main { display: flex; flex-direction: column; gap: 14px; min-width: 0; }

  /* Top Header Row */
  .header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 14px;
    flex-wrap: wrap;
    padding: 4px 6px;
  }
  .greeting h1 {
    margin: 0;
    font-size: 26px;
    font-weight: 600;
    letter-spacing: -0.4px;
  }
  .greeting h1 span {
    background: linear-gradient(110deg, #e7c6eb 0%, #b48bb8 55%, #93c5fd 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
  }
  .greeting p {
    margin: 4px 0 0;
    font-size: 13px;
    color: var(--text-muted);
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .status-dot {
    width: 8px; height: 8px; border-radius: 50%;
    background: #34d399;
    box-shadow: 0 0 10px #34d399;
    display: inline-block;
  }
  .header-right { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }

  /* Liquid Glass Button & Capsule Primitives (inspired by Images 1 & 2) */
  .lg-pill, .lg-btn, .lg-icon-btn {
    position: relative;
    overflow: hidden;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    border-radius: 999px;
    border: 1px solid rgba(255, 255, 255, 0.34);
    color: #fff;
    font-weight: 500;
    cursor: pointer;
    text-decoration: none;
    user-select: none;
    backdrop-filter: blur(18px) saturate(175%);
    transition: transform .18s ease, box-shadow .22s ease, border-color .18s ease;
    box-shadow:
      0 10px 24px rgba(0, 0, 0, 0.48),
      inset 0 2px 2px rgba(255, 255, 255, 0.56),
      inset 0 -3px 6px rgba(0, 0, 0, 0.52);
  }
  .lg-btn::before, .lg-icon-btn::before {
    content: "";
    position: absolute;
    left: 10%;
    right: 10%;
    top: 2px;
    height: 44%;
    border-radius: 999px;
    background: linear-gradient(180deg, rgba(255, 255, 255, 0.42) 0%, rgba(255, 255, 255, 0.0) 100%);
    pointer-events: none;
  }
  .lg-btn:hover, .lg-icon-btn:hover { transform: translateY(-1.5px); border-color: rgba(255,255,255,0.58); }
  .lg-btn:active, .lg-icon-btn:active { transform: translateY(0.5px) scale(0.985); }

  .lg-btn { padding: 10px 18px; font-size: 13px; }
  .lg-btn.sm { padding: 6px 13px; font-size: 12px; }
  .lg-icon-btn { width: 40px; height: 40px; padding: 0; background: linear-gradient(160deg, rgba(255,255,255,0.16), rgba(14,16,26,0.72)); }

  /* Color-tinted Caustic Glass Variants matching Image 1 */
  .lg-obsidian {
    background: linear-gradient(145deg, rgba(44, 34, 62, 0.72), rgba(10, 9, 16, 0.92));
    box-shadow:
      0 12px 28px rgba(139, 92, 246, 0.26),
      inset 0 2px 3px rgba(255, 255, 255, 0.55),
      inset 0 -3px 6px rgba(0, 0, 0, 0.65);
  }
  .lg-plum {
    background: linear-gradient(135deg, rgba(214, 134, 186, 0.62), rgba(118, 56, 128, 0.65) 55%, rgba(245, 138, 92, 0.48));
    box-shadow:
      0 12px 28px var(--amber-glow),
      inset 0 2px 3px rgba(255, 255, 255, 0.62),
      inset 0 -3px 6px rgba(0, 0, 0, 0.42);
  }
  .lg-cyan {
    background: linear-gradient(145deg, rgba(56, 189, 248, 0.42), rgba(12, 32, 64, 0.82));
    box-shadow:
      0 12px 26px var(--cyan-glow),
      inset 0 2px 3px rgba(255, 255, 255, 0.58),
      inset 0 -3px 6px rgba(0, 0, 0, 0.5);
  }
  .lg-emerald {
    background: linear-gradient(145deg, rgba(52, 211, 153, 0.42), rgba(14, 48, 36, 0.82));
    box-shadow:
      0 10px 24px var(--emerald-glow),
      inset 0 2px 2px rgba(255, 255, 255, 0.56),
      inset 0 -3px 6px rgba(0, 0, 0, 0.48);
  }
  .lg-rose {
    background: linear-gradient(145deg, rgba(244, 63, 94, 0.46), rgba(58, 14, 24, 0.84));
    box-shadow:
      0 10px 22px var(--rose-glow),
      inset 0 2px 2px rgba(255, 255, 255, 0.52),
      inset 0 -3px 6px rgba(0, 0, 0, 0.52);
  }

  /* Liquid Glass Switch (Image 1 Switch widget) */
  .lg-switch {
    display: inline-flex;
    align-items: center;
    gap: 10px;
    padding: 5px 7px 5px 14px;
    border-radius: 999px;
    border: 1px solid rgba(255,255,255,0.28);
    background: linear-gradient(155deg, rgba(30,28,44,0.84), rgba(10,10,16,0.92));
    box-shadow: inset 0 2px 3px rgba(255,255,255,0.34), 0 8px 20px rgba(37, 99, 235, 0.25);
    cursor: pointer;
    font-size: 12.5px;
    color: #fff;
  }
  .lg-switch input { display: none; }
  .switch-track {
    width: 46px; height: 24px;
    border-radius: 999px;
    background: linear-gradient(90deg, rgba(59, 130, 246, 0.65), rgba(168, 85, 247, 0.72));
    border: 1px solid rgba(255,255,255,0.32);
    position: relative;
    transition: all .22s ease;
    box-shadow: inset 0 2px 6px rgba(0,0,0,0.45);
  }
  .switch-knob {
    position: absolute;
    top: 2px; left: 22px;
    width: 18px; height: 18px;
    border-radius: 50%;
    background: radial-gradient(circle at 35% 30%, #ffffff, #e2e8f0);
    box-shadow: 0 2px 6px rgba(0,0,0,0.45);
    transition: left .22s cubic-bezier(.22,1,.36,1);
  }
  .lg-switch input:not(:checked) + .switch-track {
    background: rgba(255,255,255,0.14);
  }
  .lg-switch input:not(:checked) + .switch-track .switch-knob {
    left: 2px;
  }

  /* User / Sovereign Badge */
  .sovereign-chip {
    display: flex; align-items: center; gap: 10px;
    padding: 5px 14px 5px 6px;
    border-radius: 999px;
    border: 1px solid var(--border-glass);
    background: rgba(255,255,255,0.05);
    backdrop-filter: blur(14px);
  }
  .crown-avatar {
    width: 30px; height: 30px; border-radius: 50%;
    display: grid; place-items: center;
    background: linear-gradient(135deg, #f3d2ff, #9b6b9e);
    color: #120b18; font-weight: 800; font-size: 13px;
    box-shadow: inset 0 1px 2px rgba(255,255,255,0.85);
  }
  .sovereign-meta b { display: block; font-size: 12.5px; }
  .sovereign-meta small { display: block; font-size: 11px; color: var(--text-muted); }

  /* Controls Row: Pill Switcher + Ask Input */
  .controls-bar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
    padding: 0 4px;
  }
  .glass-tabs {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 4px;
    border-radius: 999px;
    background: rgba(14, 11, 19, 0.78);
    border: 1px solid rgba(255,255,255,0.16);
    box-shadow: inset 0 2px 6px rgba(0,0,0,0.45);
  }
  .tab-pill {
    border: 1px solid transparent;
    background: transparent;
    color: var(--text-muted);
    padding: 7px 16px;
    border-radius: 999px;
    font-size: 12.5px;
    font-weight: 500;
    cursor: pointer;
    transition: all .2s ease;
  }
  .tab-pill.active {
    color: #fff;
    background: linear-gradient(145deg, rgba(183, 132, 183, 0.52), rgba(74, 52, 86, 0.65));
    border-color: rgba(255,255,255,0.34);
    box-shadow: 0 6px 16px rgba(168, 108, 172, 0.3), inset 0 1.5px 2px rgba(255,255,255,0.52);
  }

  /* Ask MAX Liquid Search Field (Image 1 Text field + Image 3 Ask bar) */
  .ask-bar {
    position: relative;
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 320px;
    flex: 0 1 430px;
    padding: 4px 5px 4px 14px;
    border-radius: 999px;
    background: linear-gradient(155deg, rgba(255,255,255,0.12), rgba(14,12,20,0.78));
    border: 1px solid rgba(255,255,255,0.28);
    box-shadow:
      0 10px 24px rgba(0,0,0,0.42),
      inset 0 1.5px 2px rgba(255,255,255,0.45),
      inset 0 -2px 5px rgba(0,0,0,0.45);
    backdrop-filter: blur(18px);
  }
  .ask-bar input {
    flex: 1;
    border: none;
    outline: none;
    background: transparent;
    color: #fff;
    font-size: 13px;
    min-width: 0;
  }
  .ask-bar input::placeholder { color: #b7aec4; }

  /* Bento Grid matching Reference Image 3 */
  .bento-top {
    display: grid;
    grid-template-columns: 1.02fr 1.25fr 1.28fr;
    gap: 14px;
  }
  .stack-col { display: flex; flex-direction: column; gap: 14px; }
  .glass-card {
    position: relative;
    border-radius: 20px;
    padding: 16px 18px;
    background: var(--card-bg);
    border: 1px solid var(--border-glass);
    box-shadow:
      0 14px 32px rgba(0, 0, 0, 0.38),
      inset 0 1px 0 rgba(255, 255, 255, 0.16);
    backdrop-filter: blur(20px) saturate(140%);
    overflow: hidden;
  }
  .glass-card.featured {
    background:
      radial-gradient(280px 180px at 50% 108%, rgba(196, 134, 198, 0.44), transparent 72%),
      rgba(22, 16, 29, 0.78);
    border-color: rgba(255, 255, 255, 0.22);
  }
  .card-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    margin-bottom: 12px;
  }
  .card-head h2 { margin: 0; font-size: 14.5px; font-weight: 600; color: #f4effa; }
  .hero-stat {
    font-size: 32px;
    font-weight: 700;
    letter-spacing: -0.8px;
    margin: 4px 0 6px;
  }
  .sub-note { font-size: 12.5px; color: var(--text-muted); line-height: 1.45; }

  /* Subsystems List */
  .list-rows { display: flex; flex-direction: column; gap: 9px; max-height: 245px; overflow-y: auto; }
  .list-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    padding: 8px 10px;
    border-radius: 12px;
    background: rgba(255,255,255,0.03);
    border: 1px solid rgba(255,255,255,0.06);
  }
  .row-left { display: flex; align-items: center; gap: 10px; min-width: 0; }
  .row-icon {
    width: 30px; height: 30px; border-radius: 10px;
    display: grid; place-items: center; flex-shrink: 0;
    background: rgba(183,132,183,0.16);
    border: 1px solid rgba(255,255,255,0.16);
    font-size: 13px;
  }
  .row-title { font-size: 13px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .row-sub { font-size: 11px; color: var(--text-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 175px; }
  .row-right { text-align: right; flex-shrink: 0; }
  .row-val { font-size: 12.5px; font-weight: 600; }
  .row-delta { font-size: 11px; color: #34d399; }
  .row-delta.warn { color: #fbbf24; }

  /* 2x2 Mini Tiles Grid (Right Bento Card) */
  .mini-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
  }
  .mini-tile {
    border-radius: 14px;
    padding: 12px;
    background: var(--card-bg-alt);
    border: 1px solid rgba(255,255,255,0.1);
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.14);
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-height: 104px;
  }
  .mini-val { font-size: 19px; font-weight: 700; }
  .mini-tag { font-size: 11.5px; color: #34d399; margin-top: 2px; }
  .mini-foot { display: flex; justify-content: space-between; align-items: center; font-size: 11px; color: var(--text-muted); margin-top: 10px; }

  /* Bottom Telemetry + Operations Deck */
  .bento-bottom {
    display: grid;
    grid-template-columns: 1.25fr 1fr;
    gap: 14px;
  }
  .chart-wrap { position: relative; height: 185px; margin-top: 6px; }
  .chart-wrap svg { width: 100%; height: 100%; overflow: visible; }
  .inline-form { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 10px; }
  .glass-input {
    flex: 1;
    min-width: 140px;
    padding: 9px 14px;
    border-radius: 999px;
    border: 1px solid rgba(255,255,255,0.2);
    background: rgba(8, 7, 13, 0.72);
    color: #fff;
    font-size: 12.5px;
    outline: none;
  }
  .glass-input:focus { border-color: rgba(183, 132, 183, 0.65); }

  .badge-pill {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 10.5px;
    font-weight: 600;
    background: rgba(183, 132, 183, 0.2);
    border: 1px solid rgba(255, 255, 255, 0.16);
    color: #f3e8ff;
  }

  .ask-reply {
    margin-top: 8px;
    padding: 10px 14px;
    border-radius: 14px;
    background: rgba(10, 8, 16, 0.75);
    border: 1px solid rgba(255,255,255,0.14);
    font-size: 12.5px;
    color: #e9d5ff;
    white-space: pre-wrap;
    display: none;
  }

  /* Floating Liquid Glass Bottom Dock (Image 2 Crystal Refraction Pill) */
  .liquid-dock-wrap {
    position: fixed;
    left: 50%;
    bottom: 18px;
    transform: translateX(-50%);
    z-index: 40;
  }
  .liquid-dock {
    position: relative;
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 7px 10px;
    border-radius: 999px;
    background: linear-gradient(180deg, rgba(255,255,255,0.24) 0%, rgba(255,255,255,0.08) 52%, rgba(160,185,220,0.16) 100%);
    border: 1px solid rgba(255, 255, 255, 0.48);
    backdrop-filter: blur(26px) saturate(190%);
    box-shadow:
      0 18px 42px rgba(0, 0, 0, 0.58),
      inset 0 2px 3px rgba(255, 255, 255, 0.75),
      inset 0 -3px 6px rgba(0, 0, 0, 0.32);
  }
  .liquid-dock::before {
    content: "";
    position: absolute;
    left: 24px; right: 24px; top: 2px; height: 38%;
    border-radius: 999px;
    background: linear-gradient(180deg, rgba(255,255,255,0.48), rgba(255,255,255,0));
    pointer-events: none;
  }
  .dock-item {
    display: inline-flex;
    flex-direction: column;
    align-items: center;
    gap: 3px;
    padding: 6px 18px;
    border-radius: 999px;
    border: none;
    background: transparent;
    color: #f8fafc;
    font-size: 11px;
    font-weight: 600;
    cursor: pointer;
    text-decoration: none;
    transition: all .2s ease;
  }
  .dock-item.active, .dock-item:hover {
    background: rgba(255, 255, 255, 0.22);
    box-shadow: inset 0 1px 2px rgba(255,255,255,0.55);
  }
  .dock-item svg { width: 18px; height: 18px; }

  pre.audit-pre {
    margin: 0;
    font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
    font-size: 11.5px;
    line-height: 1.5;
    color: #d8cce6;
    background: rgba(7, 5, 11, 0.65);
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 14px;
    padding: 12px;
    max-height: 175px;
    overflow-y: auto;
    white-space: pre-wrap;
  }

  @media (max-width: 1120px) {
    .app-shell { grid-template-columns: 1fr; }
    .sidebar { flex-direction: row; flex-wrap: wrap; align-items: center; }
    .nav-group { flex-direction: row; flex-wrap: wrap; }
    .bento-top, .bento-bottom { grid-template-columns: 1fr; }
  }
</style>
</head>
<body>

<div class="app-frame">
  <div class="app-shell">
    <!-- Left Navigation Sidebar -->
    <aside class="sidebar">
      <div>
        <div class="brand">
          <div class="brand-orb">
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="white" stroke-width="2">
              <path d="M12 3l2.6 5.3L20 9.2l-4 3.9.9 5.5L12 16l-4.9 2.6.9-5.5-4-3.9 5.4-.9L12 3z"/>
            </svg>
          </div>
          <span>MAX · AI Kingdom</span>
        </div>
        <div class="nav-group">
          <button class="nav-btn active" onclick="setSection('overview', this)">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>
            Command Overview
          </button>
          <button class="nav-btn" onclick="triggerAction('/v1/max/unified', {discover_if_empty:true, use_llm:getLlm()}, 'Running 15-Step Unified Cycle...')">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M21 12a9 9 0 11-2.64-6.36"/><path d="M21 3v6h-6"/></svg>
            Unified Cycle
          </button>
          <button class="nav-btn" onclick="setSection('tasks', this)">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="4" width="18" height="16" rx="3"/><path d="M8 9h8M8 13h5"/></svg>
            Tasks & Approvals
          </button>
          <button class="nav-btn" onclick="setSection('vision', this)">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7z"/><circle cx="12" cy="12" r="3"/></svg>
            Vision & Code Review
          </button>
          <button class="nav-btn" onclick="setSection('audit', this)">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 2l7 4v6c0 5-3.5 8.5-7 10-3.5-1.5-7-5-7-10V6l7-4z"/></svg>
            Security & Audit Log
          </button>
        </div>
      </div>

      <div class="nav-group" style="padding-top:16px; border-top:1px solid rgba(255,255,255,0.08);">
        <button class="nav-btn" onclick="triggerAction('/v1/max/recover', {}, 'Scanning interrupted tasks...')">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 013 3L7 19l-4 1 1-4L16.5 3.5z"/></svg>
          Auto-Recovery
        </button>
        <a class="nav-btn" href="http://127.0.0.1:8010/dashboard" target="_blank">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M3 10l9-7 9 7v10a1 1 0 01-1 1h-5v-6H9v6H4a1 1 0 01-1-1V10z"/></svg>
          Royal Command Hub
        </a>
      </div>
    </aside>

    <!-- Main Dashboard Column -->
    <main class="main">
      <!-- Top Greeting & Sovereign Bar -->
      <header class="header">
        <div class="greeting">
          <h1>Welcome, <span>KING</span></h1>
          <p><span class="status-dot" id="dbDot"></span> <span id="headerSummary">Connecting MAX Autonomous Developer & PostgreSQL...</span></p>
        </div>

        <div class="header-right">
          <label class="lg-switch" title="Toggle Local Ollama qwen2.5-coder:3b">
            <span>Local LLM</span>
            <input type="checkbox" id="llmToggle" checked>
            <span class="switch-track"><span class="switch-knob"></span></span>
          </label>
          <button class="lg-icon-btn" onclick="refreshAll()" title="Refresh Telemetry">
            <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="white" stroke-width="2"><path d="M23 4v6h-6"/><path d="M1 20v-6h6"/><path d="M3.51 9a9 9 0 0114.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0020.49 15"/></svg>
          </button>
          <button class="lg-icon-btn" onclick="setSection('tasks')" title="Pending KING Approvals">
            <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="white" stroke-width="2"><path d="M18 8a6 6 0 10-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 01-3.46 0"/></svg>
          </button>
          <div class="sovereign-chip">
            <div class="crown-avatar">K</div>
            <div class="sovereign-meta">
              <b>KING Authority</b>
              <small>Level 4 · Ollama + PG14</small>
            </div>
          </div>
        </div>
      </header>

      <!-- Capsule Filter Pills + Ask MAX Liquid Search -->
      <div class="controls-bar">
        <div class="glass-tabs">
          <button class="tab-pill active" onclick="setViewFilter('all', this)">Workspace</button>
          <button class="tab-pill" onclick="setViewFilter('agents', this)">7 Agent Roles</button>
          <button class="tab-pill" onclick="setViewFilter('hardware', this)">GTX 1650 · RAM</button>
        </div>

        <div class="ask-bar">
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="#d8b4fe" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="M21 21l-4.35-4.35"/></svg>
          <input id="askInput" placeholder="Ask MAX anything about AI Kingdom..." onkeydown="if(event.key==='Enter') askMax()">
          <button class="lg-btn sm lg-obsidian" onclick="askMax()">Ask MAX</button>
        </div>
      </div>

      <div id="askOut" class="ask-reply"></div>

      <!-- Top Bento Row -->
      <section class="bento-top">
        <!-- Left Column: Metric + Featured Action Card -->
        <div class="stack-col">
          <div class="glass-card">
            <div class="card-head">
              <h2>Autonomous Throughput</h2>
              <span class="badge-pill" id="schemaBadge">max</span>
            </div>
            <div class="hero-stat" id="successMetric">100.0%</div>
            <div class="sub-note" id="taskRatioNote">Loading PostgreSQL task metrics...</div>
          </div>

          <div class="glass-card featured">
            <div class="card-head">
              <h2>Autonomous Engine Control</h2>
              <span class="badge-pill">15-Step Lifecycle</span>
            </div>
            <p class="sub-note" style="margin-top:0; margin-bottom:14px;">
              Observe project health, orchestrate 7 specialized roles, review diffs, verify tests, and checkpoint cleanly.
            </p>
            <div style="display:flex; flex-wrap:wrap; gap:8px;">
              <button class="lg-btn lg-obsidian" onclick="triggerAction('/v1/max/unified', {discover_if_empty:true, use_llm:getLlm()}, 'Running Unified Cycle...')">
                <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="4"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/></svg>
                Unified Cycle
              </button>
              <button class="lg-btn lg-plum" onclick="triggerAction('/v1/max/run', {discover_if_empty:true, use_llm:getLlm()}, 'Running single MAX cycle...')">
                Run Cycle
              </button>
              <button class="lg-btn sm lg-cyan" onclick="triggerAction('/v1/max/loop', {max_cycles:3, interval_seconds:1, discover_if_empty:true, use_llm:getLlm()}, 'Running 3 cycles...')">
                Run 3 Cycles
              </button>
            </div>
          </div>
        </div>

        <!-- Center Column: Engine & Subsystem Matrix -->
        <div class="glass-card">
          <div class="card-head">
            <h2>Engine & Vision Matrix</h2>
            <div class="glass-tabs" style="padding:2px;">
              <button class="tab-pill active" style="padding:4px 10px;font-size:11px;" onclick="setMatrixTab('engines', this)">Subsystems</button>
              <button class="tab-pill" style="padding:4px 10px;font-size:11px;" onclick="setMatrixTab('goals', this)">Goals</button>
              <button class="tab-pill" style="padding:4px 10px;font-size:11px;" onclick="setMatrixTab('deps', this)">Deps</button>
              <button class="tab-pill" style="padding:4px 10px;font-size:11px;" onclick="setMatrixTab('models', this)">Models</button>
              <button class="tab-pill" style="padding:4px 10px;font-size:11px;" onclick="setMatrixTab('memory', this)">Memory</button>
            </div>
          </div>
          <div id="matrixList" class="list-rows">Loading subsystems...</div>
          <div style="display:flex; gap:8px; flex-wrap:wrap; margin-top:12px;">
            <button class="lg-btn sm lg-cyan" onclick="triggerAction('/v1/max/index', {}, 'Indexing codebase...')">Index Codebase</button>
            <button class="lg-btn sm lg-emerald" onclick="triggerAction('/v1/max/discover', {}, 'Discovering opportunities...')">Discover Work</button>
            <button class="lg-btn sm lg-obsidian" onclick="triggerAction('/v1/max/review', {}, 'Running Independent Code Review...')">Code Review</button>
          </div>
        </div>

        <!-- Right Column: 2x2 Hardware & Intelligence Grid -->
        <div class="glass-card">
          <div class="card-head">
            <h2>System Telemetry</h2>
            <button class="lg-btn sm lg-obsidian" onclick="triggerAction('/v1/max/self-improve', {}, 'Generating improvement insights...')">Self-Improve</button>
          </div>
          <div class="mini-grid">
            <div class="mini-tile">
              <div>
                <div class="mini-val" id="cpuVal">--%</div>
                <div class="mini-tag" id="ramTag">RAM --%</div>
              </div>
              <div class="mini-foot"><span>Host CPU / RAM</span><span id="ramFree">-- MB free</span></div>
            </div>
            <div class="mini-tile">
              <div>
                <div class="mini-val" id="vramVal">-- MiB</div>
                <div class="mini-tag" id="ctxTag">ctx 8192</div>
              </div>
              <div class="mini-foot"><span>GTX 1650 VRAM</span><span>4096 MiB max</span></div>
            </div>
            <div class="mini-tile">
              <div>
                <div class="mini-val" id="depsVal">-- / --</div>
                <div class="mini-tag" id="ueTag">UE -- modules</div>
              </div>
              <div class="mini-foot"><span>Dependencies</span><span>Py & Unreal</span></div>
            </div>
            <div class="mini-tile">
              <div>
                <div class="mini-val" id="docsVal">Synced</div>
                <div class="mini-tag" id="filesTag">-- indexed</div>
              </div>
              <div class="mini-foot"><span>Docs & Vision</span><span>Arch verified</span></div>
            </div>
          </div>
        </div>
      </section>

      <!-- Bottom Bento Row: Execution Curve + Tasks & Approvals -->
      <section class="bento-bottom">
        <!-- Interactive Execution Curve & Audit -->
        <div class="glass-card" id="auditSection">
          <div class="card-head">
            <h2>Execution Curve & Recent Engine Audit Log</h2>
            <div class="glass-tabs" style="padding:2px;">
              <button class="tab-pill active" style="padding:4px 9px;font-size:11px;">Live</button>
              <button class="tab-pill" style="padding:4px 9px;font-size:11px;" onclick="refreshAll()">Sync</button>
            </div>
          </div>
          <div class="chart-wrap">
            <svg viewBox="0 0 600 175" preserveAspectRatio="none">
              <defs>
                <linearGradient id="plumArea" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stop-color="#d89cd8" stop-opacity="0.45"/>
                  <stop offset="100%" stop-color="#d89cd8" stop-opacity="0.0"/>
                </linearGradient>
                <linearGradient id="lineStroke" x1="0" y1="0" x2="1" y2="0">
                  <stop offset="0%" stop-color="#e9c3ec"/>
                  <stop offset="55%" stop-color="#b784b7"/>
                  <stop offset="100%" stop-color="#7dd3fc"/>
                </linearGradient>
              </defs>
              <g stroke="rgba(255,255,255,0.06)" stroke-width="1">
                <line x1="0" y1="35" x2="600" y2="35"/>
                <line x1="0" y1="75" x2="600" y2="75"/>
                <line x1="0" y1="115" x2="600" y2="115"/>
                <line x1="0" y1="155" x2="600" y2="155"/>
              </g>
              <path id="curveArea" d="M 0,130 C 80,120 120,70 190,82 C 260,95 310,48 385,62 C 455,74 510,36 600,44 L 600,175 L 0,175 Z" fill="url(#plumArea)"/>
              <path id="curveLine" d="M 0,130 C 80,120 120,70 190,82 C 260,95 310,48 385,62 C 455,74 510,36 600,44" fill="none" stroke="url(#lineStroke)" stroke-width="2.6"/>
              <circle cx="385" cy="62" r="5.5" fill="#f5d0fe" stroke="#ffffff" stroke-width="2"/>
            </svg>
          </div>
          <pre id="auditBox" class="audit-pre">Loading recent engine audit entries...</pre>
        </div>

        <!-- Task Queue + KING Approvals -->
        <div class="glass-card" id="tasksSection">
          <div class="card-head">
            <h2>KING Approval Center & Tasks</h2>
            <div style="display:flex; gap:6px; align-items:center;">
              <div class="glass-tabs" style="padding:2px;">
                <button class="tab-pill active" style="padding:3px 9px;font-size:10.5px;" onclick="setApprovalFilter('pending', this)">Pending</button>
                <button class="tab-pill" style="padding:3px 9px;font-size:10.5px;" onclick="setApprovalFilter('approved', this)">Approved</button>
                <button class="tab-pill" style="padding:3px 9px;font-size:10.5px;" onclick="setApprovalFilter('all', this)">All</button>
              </div>
              <span class="badge-pill" id="approvalCountBadge">0 pending</span>
            </div>
          </div>

          <div id="approvalsBox" style="margin-bottom:12px;"></div>
          <div style="display:flex; gap:6px; flex-wrap:wrap; margin-bottom:10px;">
            <button class="lg-btn sm lg-obsidian" onclick="triggerAction('/v1/max/loop/control', {action:'paused'}, 'Loop paused cleanly.')">Pause Loop</button>
            <button class="lg-btn sm lg-rose" onclick="triggerAction('/v1/max/loop/control', {action:'stopped'}, 'Loop stopped cleanly.')">Stop Loop</button>
            <span class="badge-pill" id="loopStateBadge">loop: idle</span>
          </div>

          <div class="inline-form">
            <input class="glass-input" id="taskTitle" placeholder="New task title...">
            <input class="glass-input" id="taskDesc" placeholder="Details (optional)">
            <button class="lg-btn sm lg-emerald" onclick="enqueueTask()">Enqueue</button>
          </div>

          <div id="tasksBox" class="list-rows" style="max-height:220px;">Loading tasks...</div>
        </div>
      </section>
    </main>
  </div>
</div>

<!-- Liquid Glass Approval Diff & Impact Inspector Modal -->
<div id="approvalModal" style="display:none; position:fixed; inset:0; z-index:80; background:rgba(5,4,8,0.72); backdrop-filter:blur(14px); align-items:center; justify-content:center; padding:20px;">
  <div class="glass-card featured" style="max-width:680px; width:100%; max-height:85vh; overflow-y:auto;">
    <div class="card-head">
      <h2 id="modalTitle">Approval Request</h2>
      <button class="lg-btn sm lg-obsidian" onclick="closeApprovalModal()">Close</button>
    </div>
    <div class="sub-note" id="modalMeta" style="margin-bottom:8px;"></div>
    <div id="modalImpact" style="font-size:12.5px; color:#f3e8ff; margin-bottom:8px;"></div>
    <div id="modalRollback" style="font-size:12px; color:#bae6fd; margin-bottom:10px;"></div>
    <pre id="modalDiff" class="audit-pre" style="max-height:220px; margin-bottom:12px;"></pre>
    <input id="modalDecisionNote" class="glass-input" style="width:100%; margin-bottom:12px;" placeholder="Optional KING decision note...">
    <div id="modalActions" style="display:flex; gap:8px; justify-content:flex-end;"></div>
  </div>
</div>

<!-- Floating Crystal Liquid Glass Dock (inspired by Reference Image 2) -->
<div class="liquid-dock-wrap">
  <nav class="liquid-dock" aria-label="MAX Quick Dock">
    <button class="dock-item active" onclick="setSection('overview')">
      <svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 3l9 8h-3v9h-5v-6h-2v6H6v-9H3l9-8z"/></svg>
      <span>Home</span>
    </button>
    <button class="dock-item" onclick="triggerAction('/v1/max/unified', {discover_if_empty:true, use_llm:getLlm()}, 'Launching Unified Cycle...')">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="4" y="4" width="6" height="6" rx="1.5"/><rect x="14" y="4" width="6" height="6" rx="1.5"/><rect x="4" y="14" width="6" height="6" rx="1.5"/><rect x="14" y="14" width="6" height="6" rx="1.5"/></svg>
      <span>Unified</span>
    </button>
    <button class="dock-item" onclick="triggerAction('/v1/max/discover', {}, 'Discovering next task...')">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="2"/><path d="M16.24 7.76a6 6 0 010 8.49M7.76 16.24a6 6 0 010-8.49M19.07 4.93a10 10 0 010 14.14M4.93 19.07a10 10 0 010-14.14"/></svg>
      <span>Discover</span>
    </button>
    <a class="dock-item" href="http://127.0.0.1:8010/dashboard" target="_blank">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 19h16M5 15l3-7 4 4 4-4 3 7H5z"/></svg>
      <span>Kingdom</span>
    </a>
  </nav>
</div>

<script>
let _cache = { report: null, perf: null, vision: null, deps: null, docs: null, si: null, models: null, memory: null, approvals: [] };
let _matrixMode = 'engines';
let _approvalStatus = 'pending';

function openApprovalModal(aid) {
  const item = (_cache.approvals || []).find(x => Number(x.id) === Number(aid));
  if (!item) return;
  document.getElementById('modalTitle').textContent = `Approval #${item.id} · ${item.action_type} (${item.risk_tier})`;
  document.getElementById('modalMeta').textContent = `${item.description || ''} · Status: ${item.status}`;
  const files = Array.isArray(item.affected_files_json) && item.affected_files_json.length ? item.affected_files_json.join(', ') : 'None listed';
  document.getElementById('modalImpact').textContent = `Impact: ${item.impact_summary || 'Standard risk gate'} | Files: ${files}`;
  document.getElementById('modalRollback').textContent = `Rollback plan: ${item.rollback_plan || 'Restore git/PG checkpoint'}`;
  document.getElementById('modalDiff').textContent = item.diff_preview || '(No diff preview provided)';
  document.getElementById('modalDecisionNote').value = item.decision_note || '';
  const actionsEl = document.getElementById('modalActions');
  if (item.status === 'pending') {
    actionsEl.innerHTML = `
      <button class="lg-btn sm lg-emerald" onclick="decideFromModal(${item.id}, true)">✓ Approve</button>
      <button class="lg-btn sm lg-rose" onclick="decideFromModal(${item.id}, false)">Deny</button>`;
  } else {
    actionsEl.innerHTML = `<span class="badge-pill">Decided by ${item.decided_by || 'KING'}</span>`;
  }
  document.getElementById('approvalModal').style.display = 'flex';
}

function closeApprovalModal() {
  document.getElementById('approvalModal').style.display = 'none';
}

async function decideFromModal(aid, approve) {
  const note = document.getElementById('modalDecisionNote').value.trim();
  await triggerAction(`/v1/max/approvals/${aid}/${approve ? 'approve' : 'deny'}`, { decision_note: note }, `${approve ? 'Approved' : 'Denied'} #${aid}`);
  closeApprovalModal();
}

async function batchApprovePending() {
  const ids = (_cache.approvals || []).filter(a => a.status === 'pending').map(a => a.id);
  if (!ids.length) return;
  await triggerAction('/v1/max/approvals/batch', { approval_ids: ids, approve: true, decision_note: 'Batch approved from Liquid Glass Approval Center' }, `Batch approved ${ids.length} request(s).`);
}

function getLlm() {
  const el = document.getElementById('llmToggle');
  return el ? !!el.checked : true;
}

function showReply(msg) {
  const box = document.getElementById('askOut');
  box.style.display = 'block';
  box.textContent = typeof msg === 'string' ? msg : JSON.stringify(msg, null, 2);
}

async function api(url, opts) {
  const r = await fetch(url, opts);
  return r.json();
}

async function triggerAction(url, body, busyMsg) {
  if (busyMsg) showReply(busyMsg);
  const res = await api(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body || {})
  });
  showReply(res);
  await refreshAll();
  return res;
}

async function delJson(url) {
  await api(url, { method: 'DELETE' });
  await refreshAll();
}

async function askMax() {
  const inp = document.getElementById('askInput');
  const prompt = inp.value.trim();
  if (!prompt) return;
  showReply('MAX is thinking via local Ollama...');
  const res = await api('/v1/max/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ prompt })
  });
  showReply(res.response || res);
  await refreshAll();
}

async function enqueueTask() {
  const titleEl = document.getElementById('taskTitle');
  const descEl = document.getElementById('taskDesc');
  const title = titleEl.value.trim();
  const description = descEl.value.trim();
  if (!title) return;
  await triggerAction('/v1/max/tasks', { title, description, priority: 60 }, `Enqueued task: ${title}`);
  titleEl.value = '';
  descEl.value = '';
}

function setSection(name, btn) {
  if (btn) {
    document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
  }
  const target = name === 'tasks' ? document.getElementById('tasksSection')
    : name === 'audit' ? document.getElementById('auditSection')
    : null;
  if (target) target.scrollIntoView({ behavior: 'smooth', block: 'center' });
}

function setViewFilter(mode, btn) {
  document.querySelectorAll('.controls-bar .tab-pill').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  if (mode === 'agents') setMatrixTab('engines');
  if (mode === 'hardware') showReply(_cache.perf || 'Collecting telemetry...');
}

function setMatrixTab(mode, btn) {
  _matrixMode = mode;
  if (btn && btn.parentElement) {
    btn.parentElement.querySelectorAll('.tab-pill').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
  }
  renderMatrix();
}

function renderMatrix() {
  const el = document.getElementById('matrixList');
  if (_matrixMode === 'goals' && _cache.vision && _cache.vision.roadmap) {
    const goals = _cache.vision.roadmap.goals || [];
    el.innerHTML = goals.map(g => `
      <div class="list-row">
        <div class="row-left">
          <div class="row-icon">◆</div>
          <div><div class="row-title">${g.title}</div><div class="row-sub">${g.domain} · ${g.notes || ''}</div></div>
        </div>
        <div class="row-right"><div class="row-val">${g.progress_pct}%</div><div class="row-delta">${g.status}</div></div>
      </div>`).join('') || 'No vision goals recorded.';
    return;
  }
  if (_matrixMode === 'models' && _cache.models) {
    const routing = _cache.models.role_routing || {};
    el.innerHTML = Object.entries(routing).map(([role, mod]) => `
      <div class="list-row">
        <div class="row-left"><div class="row-icon">AI</div><div><div class="row-title">${role}</div><div class="row-sub">Ollama local route</div></div></div>
        <div class="row-right"><div class="row-val">${mod}</div><div class="row-delta">4GB Ready</div></div>
      </div>`).join('') || 'No role routes configured.';
    return;
  }
  if (_matrixMode === 'memory' && _cache.memory) {
    const eps = _cache.memory.episodes || [];
    const facts = _cache.memory.facts || [];
    el.innerHTML = [
      ...eps.map(ep => `<div class="list-row"><div class="row-left"><div class="row-icon">EP</div><div><div class="row-title">${ep.title}</div><div class="row-sub">${ep.lesson_summary || ''}</div></div></div><div class="row-right"><div class="row-val">${ep.outcome}</div><div class="row-delta">Episode</div></div></div>`),
      ...facts.slice(0, 4).map(f => `<div class="list-row"><div class="row-left"><div class="row-icon">FM</div><div><div class="row-title">${f.subject}</div><div class="row-sub">${f.content || ''}</div></div></div><div class="row-right"><div class="row-val">${f.category}</div><div class="row-delta">Fact</div></div></div>`)
    ].join('') || '<div class="sub-note">No long-term episodes/facts recorded yet.</div>';
    return;
  }
  if (_matrixMode === 'deps' && _cache.deps) {
    const py = (_cache.deps.python && _cache.deps.python.matched) || [];
    const ue = (_cache.deps.unreal && _cache.deps.unreal.modules) || [];
    el.innerHTML = [
      `<div class="list-row"><div class="row-left"><div class="row-icon">UE</div><div><div class="row-title">Unreal Engine Modules</div><div class="row-sub">${ue.join(', ')}</div></div></div><div class="row-right"><div class="row-val">${ue.length}</div><div class="row-delta">C++ Bridge</div></div></div>`,
      ...py.slice(0, 5).map(p => `<div class="list-row"><div class="row-left"><div class="row-icon">Py</div><div><div class="row-title">${p.name}</div><div class="row-sub">${p.spec}</div></div></div><div class="row-right"><div class="row-val">${p.installed}</div><div class="row-delta">Installed</div></div></div>`)
    ].join('');
    return;
  }
  const si = (_cache.si && _cache.si.analysis) || {};
  const sync = _cache.docs ? (_cache.docs.in_sync ? 'In Sync' : 'Needs Update') : 'Ready';
  const rows = [
    ['OR', 'Multi-Agent Orchestrator', '7 specialized roles · shared Ollama', '7 Roles', 'Active', false],
    ['RV', 'Independent Code Review', 'AST + secret + diff safety gate', `${(si.review_counts && si.review_counts.approved) || 0} OK`, 'Enforced', false],
    ['DC', 'Documentation Intelligence', 'docs/architecture.md vs codebase', sync, sync === 'In Sync' ? 'Verified' : 'Check', sync !== 'In Sync'],
    ['UI', 'Visual & Voice Gates', 'KING approval for desktop/sensitive', 'Gated', 'Safe', false],
  ];
  el.innerHTML = rows.map(r => `
    <div class="list-row">
      <div class="row-left">
        <div class="row-icon">${r[0]}</div>
        <div><div class="row-title">${r[1]}</div><div class="row-sub">${r[2]}</div></div>
      </div>
      <div class="row-right"><div class="row-val">${r[3]}</div><div class="row-delta ${r[5] ? 'warn' : ''}">${r[4]}</div></div>
    </div>`).join('');
}

function setApprovalFilter(st, btn) {
  _approvalStatus = st;
  if (btn && btn.parentElement) {
    btn.parentElement.querySelectorAll('.tab-pill').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
  }
  refreshAll();
}

async function refreshAll() {
  const [rep, ap, tk] = await Promise.all([
    api('/v1/max/report'),
    api(`/v1/max/approvals?status=${encodeURIComponent(_approvalStatus)}`),
    api('/v1/max/tasks'),
  ]);
  _cache.report = rep;
  const rpt = rep.report || {};
  const counts = rpt.task_counts || {};
  const totalTasks = Object.values(counts).reduce((a, b) => a + Number(b || 0), 0);
  const doneTasks = Number(counts.completed || 0);
  const rate = totalTasks ? ((doneTasks / totalTasks) * 100).toFixed(1) : '100.0';

  document.getElementById('successMetric').textContent = `${rate}%`;
  document.getElementById('taskRatioNote').textContent =
    `${doneTasks} completed of ${totalTasks} total tasks · Autonomy ${rpt.autonomy_level || 'Level 4'}`;
  document.getElementById('headerSummary').textContent =
    rpt.architecture_summary || 'AI Kingdom Autonomous Developer ready.';
  document.getElementById('filesTag').textContent =
    `${doneTasks} done · ${counts.failed || 0} fail`;

  const logs = rpt.recent_audit || [];
  document.getElementById('auditBox').textContent = logs.length
    ? logs.map(l => `[${l.engine_name}] ${l.action} -> ${l.target || '-'} (${l.outcome})`).join('\n')
    : 'No audit entries yet.';

  _cache.approvals = ap.approvals || [];
  const pendingIds = _cache.approvals.filter(a => a.status === 'pending').map(a => a.id);
  document.getElementById('approvalCountBadge').textContent = `${ap.count || 0} ${_approvalStatus}`;
  document.getElementById('approvalsBox').innerHTML = (ap.count ? ap.approvals.map(a => `
    <div class="list-row" style="margin-bottom:6px; border-color:rgba(251,146,60,0.35);">
      <div><div class="row-title">#${a.id} <span class="badge-pill">${a.risk_tier}</span> ${a.action_type} <span class="badge-pill">${a.status}</span></div>
      <div class="row-sub" style="max-width:260px;">${a.description}${a.impact_summary ? ' · ' + a.impact_summary : ''}</div></div>
      <div style="display:flex; gap:6px;">
        <button class="lg-btn sm lg-obsidian" onclick="openApprovalModal(${a.id})">Inspect</button>
        ${a.status === 'pending' ? `<button class="lg-btn sm lg-emerald" onclick="triggerAction('/v1/max/approvals/${a.id}/approve', {}, 'Approved #${a.id}')">✓</button><button class="lg-btn sm lg-rose" onclick="triggerAction('/v1/max/approvals/${a.id}/deny', {}, 'Denied #${a.id}')">✕</button>` : `<span class="badge-pill">${a.decided_by || a.status}</span>`}
      </div>
    </div>`).join('') : '') + (pendingIds.length > 1 ? `<button class="lg-btn sm lg-emerald" onclick="batchApprovePending()">✓ Approve All Pending (${pendingIds.length})</button>` : '');

  document.getElementById('tasksBox').innerHTML = (tk.tasks || []).map(t => `
    <div class="list-row">
      <div class="row-left">
        <div class="row-icon">#${t.id}</div>
        <div><div class="row-title">${t.title}</div><div class="row-sub"><span class="badge-pill">${t.status}</span> · priority ${t.priority}</div></div>
      </div>
      <div style="display:flex; gap:6px;">
        <button class="lg-btn sm lg-cyan" onclick="triggerAction('/v1/max/tasks/${t.id}/retry', {}, 'Retrying #${t.id}')">Retry</button>
        <button class="lg-btn sm lg-rose" onclick="delJson('/v1/max/tasks/${t.id}')">Del</button>
      </div>
    </div>`).join('') || '<div class="sub-note">Queue is empty. Discover or enqueue a task above.</div>';

  try {
    const [perf, vis, deps, docs, si, models, mem, loopSt] = await Promise.all([
      api('/v1/max/perf'),
      api('/v1/max/vision'),
      api('/v1/max/deps'),
      api('/v1/max/docs-sync'),
      api('/v1/max/self-improve'),
      api('/v1/max/models'),
      api('/v1/max/memory'),
      api('/v1/max/loop/control'),
    ]);
    _cache.perf = perf;
    _cache.vision = vis;
    _cache.deps = deps;
    _cache.docs = docs;
    _cache.si = si;
    _cache.models = models;
    _cache.memory = mem;
    const lb = document.getElementById('loopStateBadge');
    if (lb && loopSt) lb.textContent = `loop: ${loopSt.desired_state || 'idle'} (${loopSt.cycle_count || 0})`;

    document.getElementById('cpuVal').textContent = `${perf.cpu_percent ?? '--'}%`;
    document.getElementById('ramTag').textContent = `RAM ${perf.ram_percent ?? '--'}%`;
    document.getElementById('ramFree').textContent = `${Math.round(perf.ram_available_mb || 0)} MB free`;
    document.getElementById('vramVal').textContent = `${Math.round(perf.vram_used_mb || 0)} MiB`;
    document.getElementById('ctxTag').textContent = `ctx ${perf.recommended_num_ctx || 8192}`;
    if (deps.python) {
      const ok = (deps.python.matched || []).length;
      document.getElementById('depsVal').textContent = `${ok} / ${deps.python.declared_count || ok}`;
    }
    if (deps.unreal) {
      document.getElementById('ueTag').textContent = `UE ${deps.unreal.count || 0} modules`;
    }
    document.getElementById('docsVal').textContent = docs.in_sync ? 'Synced' : 'Needs Sync';
    renderMatrix();
  } catch (e) {}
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


@router.post("/discover")
async def max_discover() -> dict[str, Any]:
    return _get_max().tasks.discover_opportunities(enqueue_new=True)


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
async def max_list_approvals(
    status: str = "pending", limit: int = 50
) -> dict[str, Any]:
    items = _get_max().security.list_approvals(status=status, limit=limit)
    return {"approvals": items, "count": len(items)}


class BatchApprovalRequest(BaseModel):
    approval_ids: list[int]
    approve: bool
    decision_note: str = ""


class LoopControlRequest(BaseModel):
    action: str = "status"


class DecisionNoteRequest(BaseModel):
    decision_note: str = ""


@router.post("/approvals/batch")
async def max_batch_approvals(req: BatchApprovalRequest) -> dict[str, Any]:
    rows = _get_max().security.decide_approvals_batch(
        req.approval_ids,
        approve=req.approve,
        decided_by="KING",
        decision_note=req.decision_note,
    )
    return {"updated": len(rows), "approvals": rows}


@router.post("/approvals/{approval_id}/approve")
async def max_approve(
    approval_id: int, req: Optional[DecisionNoteRequest] = None
) -> dict[str, Any]:
    try:
        return _get_max().security.decide_approval(
            approval_id,
            approve=True,
            decided_by="KING",
            decision_note=req.decision_note if req else "",
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/approvals/{approval_id}/deny")
async def max_deny(
    approval_id: int, req: Optional[DecisionNoteRequest] = None
) -> dict[str, Any]:
    try:
        return _get_max().security.decide_approval(
            approval_id,
            approve=False,
            decided_by="KING",
            decision_note=req.decision_note if req else "",
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/memory")
async def max_memory_recall(query: str = "", limit: int = 8) -> dict[str, Any]:
    return _get_max().memory.recall_context(query, limit=limit)


@router.get("/models")
async def max_models_status() -> dict[str, Any]:
    return _get_max().reasoning.model_status()


@router.get("/loop/control")
async def max_loop_status() -> dict[str, Any]:
    return _get_max().recovery.get_loop_state()


@router.post("/loop/control")
async def max_loop_control(req: LoopControlRequest) -> dict[str, Any]:
    action = req.action.strip().lower()
    rec = _get_max().recovery
    if action in ("running", "paused", "stopped"):
        return rec.update_loop_state(desired_state=action)
    return rec.get_loop_state()


@router.get("/perf")
async def max_perf() -> dict[str, Any]:
    return _get_max().performance.collect_metrics(save_to_db=True)


@router.get("/deps")
async def max_deps() -> dict[str, Any]:
    return _get_max().dependencies.generate_report(save_to_db=True)


@router.get("/vision")
async def max_vision() -> dict[str, Any]:
    agent = _get_max()
    agent.vision.seed_default_goals()
    return {
        "consistency": agent.vision.check_consistency(),
        "roadmap": agent.vision.get_roadmap(),
    }


@router.post("/review")
async def max_review(use_llm: bool = False) -> dict[str, Any]:
    return _get_max().review.review_changes(use_llm=use_llm)


@router.post("/recover")
async def max_recover(use_llm: bool = False) -> dict[str, Any]:
    return _get_max().recovery.recover_interrupted(use_llm=use_llm)


@router.get("/self-improve")
async def max_self_improve_status() -> dict[str, Any]:
    agent = _get_max()
    return {
        "analysis": agent.self_improvement.analyse_performance(),
        "proposals": agent.self_improvement.list_proposals(),
    }


@router.post("/self-improve")
async def max_self_improve_propose(request_king_approval: bool = True) -> dict[str, Any]:
    return _get_max().self_improvement.generate_proposals(
        request_king_approval=request_king_approval
    )


@router.get("/docs-sync")
async def max_docs_sync() -> dict[str, Any]:
    return _get_max().documentation.check_documentation_sync()


@router.post("/unified")
async def max_unified(req: RunCycleRequest) -> dict[str, Any]:
    return _get_max().run_unified_cycle(
        discover_if_empty=req.discover_if_empty,
        use_llm=req.use_llm,
    )
