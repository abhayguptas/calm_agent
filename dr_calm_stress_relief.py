#!/usr/bin/env python3
"""
Dr. Calm – Stress Relief Agent (Entry Point)

Run with:
  uv run dr_calm_stress_relief.py serve

Then open:
  http://127.0.0.1:8080       → Internal Stream UI (join a call)
  http://127.0.0.1:8080/reports/view  → Browse session reports
"""

import json
import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).parent))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)

from dotenv import load_dotenv

load_dotenv()

try:
    import certifi
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    os.environ.setdefault("REQUESTS_CA_BUNDLE", certifi.where())
except Exception:
    pass

# ─── Vision Agents ────────────────────────────────────────────────────────────

try:
    from vision_agents.core import Agent, Runner, User
    from vision_agents.core.agents import AgentLauncher
    from vision_agents.core.runner.http.api import router, lifespan
    from vision_agents.core.runner.http.dependencies import (
        can_close_session,
        can_start_session,
        can_view_metrics,
        can_view_session,
        get_current_user as default_get_current_user,
    )
    from vision_agents.core.runner.http.options import ServeOptions
    logger.info("✓ Vision Agents imported")
except ImportError as exc:
    logger.error("FATAL: Vision Agents not available: %s", exc)
    sys.exit(1)

try:
    from agent import create_agent, join_call
    logger.info("✓ Agent implementation imported")
except ImportError as exc:
    logger.error("FATAL: Cannot import agent: %s", exc)
    sys.exit(1)

try:
    from report_store import list_reports_metadata, load_report, load_report_markdown
    logger.info("✓ Report store imported")
except ImportError as exc:
    logger.error("FATAL: Cannot import report_store: %s", exc)
    sys.exit(1)

# ─── FastAPI + Stream SDK ─────────────────────────────────────────────────────

try:
    from fastapi import FastAPI, HTTPException, Request
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import HTMLResponse, PlainTextResponse
    from pydantic import BaseModel
    from getstream import AsyncStream
    logger.info("✓ FastAPI and Stream SDK imported")
except ImportError as exc:
    logger.error("FATAL: Missing FastAPI/Stream SDK: %s", exc)
    sys.exit(1)


# ─── Auth helper (open for local/hackathon use) ───────────────────────────────

def get_current_user_override(request: Request):
    user_id = request.headers.get("X-User-Id") or "frontend-user"
    user_name = request.headers.get("X-User-Name") or "Frontend User"
    return User(id=user_id, name=user_name)


class TokenRequest(BaseModel):
    user_id: str
    name: str | None = None


# ─── FastAPI app factory ──────────────────────────────────────────────────────

def create_fastapi_app(launcher: AgentLauncher, options: ServeOptions) -> FastAPI:
    app = FastAPI(lifespan=lifespan, title="Dr. Calm")
    app.state.launcher = launcher
    app.state.options = options

    # Apply dependency overrides from ServeOptions
    app.dependency_overrides[can_start_session] = options.can_start_session
    app.dependency_overrides[can_close_session] = options.can_close_session
    app.dependency_overrides[can_view_session] = options.can_view_session
    app.dependency_overrides[can_view_metrics] = options.can_view_metrics
    app.dependency_overrides[default_get_current_user] = options.get_current_user

    # Mount Vision Agents built-in routes (call management, internal UI, etc.)
    app.include_router(router)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(options.cors_allow_origins),
        allow_credentials=options.cors_allow_credentials,
        allow_methods=list(options.cors_allow_methods),
        allow_headers=list(options.cors_allow_headers),
    )

    stream_api_key = os.getenv("STREAM_API_KEY")
    stream_api_secret = os.getenv("STREAM_API_SECRET")
    stream_client = AsyncStream(api_key=stream_api_key, api_secret=stream_api_secret)

    # ── Token endpoint (used by the internal UI) ──────────────────────────────
    @app.post("/token")
    async def create_token(request: TokenRequest):
        if not stream_api_key or not stream_api_secret:
            raise HTTPException(status_code=500, detail="Stream API keys not set")
        token = stream_client.create_token(request.user_id)
        return {
            "api_key": stream_api_key,
            "token": token,
            "user_id": request.user_id,
            "name": request.name or "User",
        }

    # ── Landing Page UI ───────────────────────────────────────────────────────
    @app.get("/", response_class=HTMLResponse)
    async def landing_page():
        """Premium landing page with proper token-based demo links."""
        # Inject API key into client-side JS
        api_key = os.getenv("STREAM_API_KEY", "")
        
        html = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>Dr. Calm – AI Stress Relief</title>
  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: radial-gradient(circle at center, #111111 0%, #050505 100%);
      min-height: 100vh;
      color: #fafafa;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      padding: 1.5rem;
    }
    .container {
      max-width: 500px;
      width: 100%;
      text-align: center;
      animation: zoomIn 0.6s cubic-bezier(0.16, 1, 0.3, 1);
    }
    @keyframes zoomIn {
      from { opacity: 0; transform: scale(0.95); }
      to { opacity: 1; transform: scale(1); }
    }
    .logo {
      font-size: 4.5rem;
      margin-bottom: 1.5rem;
      filter: drop-shadow(0 0 30px rgba(139, 92, 246, 0.4));
      cursor: default;
    }
    h1 {
      font-size: 3rem;
      font-weight: 800;
      letter-spacing: -0.03em;
      margin-bottom: 0.75rem;
      background: linear-gradient(135deg, #a78bfa, #60a5fa, #4ade80);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }
    p.subtitle {
      color: #94a3b8;
      font-size: 1.1rem;
      line-height: 1.6;
      margin-bottom: 3rem;
    }
    
    .input-group {
      background: rgba(255, 255, 255, 0.03);
      padding: 1.5rem;
      border-radius: 20px;
      border: 1px solid rgba(255, 255, 255, 0.08);
      margin-bottom: 1.5rem;
      box-shadow: 0 10px 30px -10px rgba(0,0,0,0.5);
    }
    input {
      width: 100%;
      background: rgba(0, 0, 0, 0.3);
      border: 1px solid rgba(255, 255, 255, 0.1);
      padding: 0.8rem 1rem;
      border-radius: 12px;
      color: #fff;
      font-size: 1rem;
      text-align: center;
      margin-bottom: 1rem;
      outline: none;
      transition: border-color 0.2s;
    }
    input:focus { border-color: #a78bfa; }
    
    .btn {
      width: 100%;
      padding: 0.9rem;
      border-radius: 12px;
      font-weight: 700;
      font-size: 0.95rem;
      cursor: pointer;
      transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
      border: none;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 0.6rem;
    }
    .btn-invite {
      background: linear-gradient(135deg, #8b5cf6, #6366f1);
      color: white;
      box-shadow: 0 4px 15px -3px rgba(139, 92, 246, 0.5);
    }
    .btn-invite:hover {
      transform: translateY(-2px);
      box-shadow: 0 8px 25px -5px rgba(139, 92, 246, 0.6);
    }
    .btn-invite:active { transform: translateY(0); }
    .btn-invite:disabled { opacity: 0.6; cursor: not-allowed; }
    
    .secondary-actions {
      display: flex;
      gap: 1rem;
      margin-top: 1rem;
    }
    .btn-outline {
      background: rgba(255, 255, 255, 0.05);
      border: 1px solid rgba(255, 255, 255, 0.1);
      color: #cbd5e1;
      font-size: 0.85rem;
      text-decoration: none;
      flex: 1;
    }
    .btn-outline:hover {
      background: rgba(255, 255, 255, 0.1);
      color: #fff;
    }
    
    .status-area {
      margin-top: 3rem;
      font-size: 0.8rem;
      color: #64748b;
      display: flex;
      align-items: center;
      gap: 0.5rem;
      justify-content: center;
    }
    .pulse {
      width: 8px;
      height: 8px;
      background: #22c55e;
      border-radius: 50%;
      animation: pulse 2s infinite;
    }
    @keyframes pulse {
      0% { box-shadow: 0 0 0 0 rgba(34, 197, 94, 0.4); }
      70% { box-shadow: 0 0 0 10px rgba(34, 197, 94, 0); }
      100% { box-shadow: 0 0 0 0 rgba(34, 197, 94, 0); }
    }
    #toast {
      position: fixed;
      bottom: 2rem;
      background: #1e293b;
      color: #fff;
      padding: 0.75rem 1.5rem;
      border-radius: 99px;
      font-size: 0.9rem;
      transform: translateY(100px);
      transition: transform 0.3s cubic-bezier(0.175, 0.885, 0.32, 1.275);
      box-shadow: 0 10px 25px -5px rgba(0,0,0,0.4);
      border: 1px solid rgba(255,255,255,0.1);
    }
    #toast.show { transform: translateY(0); }
  </style>
</head>
<body>
  <div class="container">
    <div class="logo">🧘</div>
    <h1>Dr. Calm</h1>
    <p class="subtitle">Join a call and speak with your AI therapy companion. Enter a unique call ID to begin.</p>
    
    <div class="input-group">
      <input type="text" id="user_name" placeholder="Your Name" value="Guest User" style="margin-bottom: 0.5rem;">
      <input type="text" id="call_id" placeholder="Enter Call ID" value="dr-calm-session">
      <button onclick="startSession()" id="inviteBtn" class="btn btn-invite">
        <span>✨</span> Invite & Join Session
      </button>
      <div class="secondary-actions">
        <a href="/reports/view" class="btn btn-outline">📊 Activity Reports</a>
      </div>
    </div>
    
    <div class="status-area">
      <span class="pulse"></span> System operating normally
    </div>
  </div>
  
  <div id="toast">Connecting...</div>

  <script>
    const STREAM_API_KEY = "[[API_KEY]]";
    const callInput = document.getElementById('call_id');
    
    async function startSession() {
      const callId = document.getElementById('call_id').value.trim();
      const userName = document.getElementById('user_name').value.trim();

      if (!callId) return showToast('Please enter a Call ID');
      if (!userName) return showToast('Please enter your Name');
      
      const btn = document.getElementById('inviteBtn');
      btn.disabled = true;
      btn.innerHTML = '<span>⏳</span> Summoning Dr. Calm...';
      
      try {
        // 1. Get token for the human user
        const tokenRes = await fetch('/token', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ user_id: 'user-' + Math.floor(Math.random() * 10000), name: userName })
        });
        
        if (!tokenRes.ok) throw new Error('Failed to get auth token');
        const tokenData = await tokenRes.json();
        
        // 2. Invite the Agent
        showToast('Summoning Dr. Calm...');
        const sessionRes = await fetch('/sessions', {
          method: 'POST',
          headers: { 
            'Content-Type': 'application/json',
            'X-User-Id': tokenData.user_id,
            'X-User-Name': tokenData.name
          },
          body: JSON.stringify({ call_id: callId, call_type: 'default' })
        });
        
        if (!sessionRes.ok) throw new Error('Failed to invite agent');
        
        // 3. Construct Demo URL with OUR API Key and Token
        const params = new URLSearchParams({
          api_key: STREAM_API_KEY,
          token: tokenData.token,
          user_id: tokenData.user_id,
          user_name: tokenData.name,
          skip_lobby: 'true'
        });
        
        const demoUrl = `https://getstream.io/video/demos/join/${callId}?${params.toString()}`;
        
        showToast('✅ Session ready! Opening call...');
        setTimeout(() => {
          window.open(demoUrl, '_blank');
        }, 800);
        
      } catch (e) {
        showToast('❌ ' + e.message);
      } finally {
        btn.disabled = false;
        btn.innerHTML = '<span>✨</span> Invite & Join Session';
      }
    }

    function showToast(msg) {
      const toast = document.getElementById('toast');
      toast.innerText = msg;
      toast.classList.add('show');
      setTimeout(() => toast.classList.remove('show'), 4000);
    }
  </script>
</body>
</html>""".replace("[[API_KEY]]", api_key)
        return html

    @app.get("/reports")
    async def list_reports() -> List[Dict[str, Any]]:
        """JSON list of all session report metadata."""
        return list_reports_metadata()

    @app.get("/reports/view", response_class=HTMLResponse)
    async def view_reports():
        """HTML table of all session reports — perfect for judge demos."""
        reports = list_reports_metadata()
        sorted_reports = sorted(reports, key=lambda x: x.get("session_id", ""), reverse=True)
        rows: List[str] = []
        for r in sorted_reports:
            sid = r.get("session_id", "")
            initial = r.get("initial_stress", "—")
            final = r.get("final_stress", "—")
            reduction = r.get("stress_reduction", "—")
            duration_s = r.get("duration_seconds") or 0
            duration_m = f"{int(duration_s // 60)}m {int(duration_s % 60)}s"
            rows.append(
                f"<tr>"
                f"<td>{sid}</td>"
                f"<td>{initial}</td>"
                f"<td>{final}</td>"
                f"<td>{reduction}</td>"
                f"<td>{duration_m}</td>"
                f"<td><a href='/reports/{sid}/view' target='_blank' style='background: rgba(96, 165, 250, 0.1); color: #60a5fa; padding: 4px 12px; border-radius: 6px; font-size: 0.8rem;'>View Report</a></td>"
                f"</tr>"
            )
        table_body = "\n".join(rows) or "<tr><td colspan='6'>No sessions yet.</td></tr>"

        html = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>Dr. Calm – Session Reports</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: linear-gradient(135deg, #0f0c29, #302b63, #24243e);
      min-height: 100vh;
      color: #e2e8f0;
      padding: 2rem;
    }
    header {
      text-align: center;
      margin-bottom: 2rem;
    }
    header h1 {
      font-size: 2.25rem;
      font-weight: 700;
      background: linear-gradient(90deg, #a78bfa, #60a5fa);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }
    header p { color: #94a3b8; margin-top: 0.5rem; font-size: 1.1rem; }
    .card {
      background: rgba(255,255,255,0.05);
      border: 1px solid rgba(255,255,255,0.1);
      border-radius: 12px;
      overflow: hidden;
      backdrop-filter: blur(12px);
      max-width: 1000px;
      margin: 0 auto;
    }
    table { width: 100%; border-collapse: collapse; }
    th {
      background: rgba(167,139,250,0.15);
      padding: 0.85rem 1rem;
      text-align: left;
      font-size: 0.75rem;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: #a78bfa;
      border-bottom: 1px solid rgba(255,255,255,0.1);
    }
    td {
      padding: 0.85rem 1rem;
      border-bottom: 1px solid rgba(255,255,255,0.05);
      font-size: 0.9rem;
      color: #cbd5e1;
    }
    tr:last-child td { border-bottom: none; }
    tr:hover td { background: rgba(255,255,255,0.03); }
    a {
      color: #60a5fa;
      text-decoration: none;
      font-weight: 500;
    }
    a:hover { color: #93c5fd; text-decoration: underline; }
    .back-btn {
      display: inline-block;
      margin-top: 2rem;
      color: #94a3b8;
      text-decoration: none;
      font-size: 0.875rem;
    }
    .back-btn:hover { color: #fff; }
  </style>
</head>
<body>
  <header>
    <h1>🧘 Session History</h1>
    <p>Therapeutic progress and session insights</p>
  </header>

  <div class="card" style="margin-bottom: 2rem; padding: 2rem; height: 350px;">
    <h2 style="font-size: 1.25rem; margin-bottom: 1.5rem; color: #a78bfa;">📈 Therapeutic Progress</h2>
    <canvas id="progressChart"></canvas>
  </div>

  <div class="card">
    <table>
      <thead>
        <tr>
          <th>Session ID</th>
          <th>Initial Stress</th>
          <th>Final Stress</th>
          <th>Δ Reduction</th>
          <th>Duration</th>
          <th>Details</th>
        </tr>
      </thead>
      <tbody>
        [[TABLE_BODY]]
      </tbody>
    </table>
  </div>
  
  <div style="text-align: center;">
    <a href="/" class="back-btn">← Back to Session Launcher</a>
  </div>

  <script>
    const historyData = [[HISTORY_DATA]];
    const ctx = document.getElementById('progressChart').getContext('2d');
    new Chart(ctx, {
      type: 'line',
      data: {
        labels: historyData.map(d => d.id.slice(-6)),
        datasets: [
          {
            label: 'Initial Stress',
            data: historyData.map(d => d.i),
            borderColor: 'rgba(167, 139, 250, 0.4)',
            backgroundColor: 'transparent',
            borderDash: [5, 5],
            borderWidth: 2,
            tension: 0.3
          },
          {
            label: 'Final Stress',
            data: historyData.map(d => d.f),
            borderColor: '#60a5fa',
            backgroundColor: 'rgba(96, 165, 250, 0.1)',
            borderWidth: 4,
            tension: 0.3,
            fill: true
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: '#94a3b8' } } },
        scales: {
          y: { min: 1, max: 10, ticks: { color: '#64748b' }, grid: { color: 'rgba(255,255,255,0.05)' } },
          x: { ticks: { color: '#64748b' }, grid: { display: false } }
        }
      }
    });
  </script>
</body>
</html>""".replace("[[TABLE_BODY]]", table_body).replace(
            "[[HISTORY_DATA]]", 
            json.dumps([{'id': r.get('session_id','?'), 'i': r.get('initial_stress', 5), 'f': r.get('final_stress', 5)} for r in sorted_reports])
        )
        return html

    @app.get("/reports/{session_id}")
    async def get_report(session_id: str) -> Dict[str, Any]:
        """Full JSON report for a session."""
        try:
            return load_report(session_id)
        except FileNotFoundError:
            raise HTTPException(status_code=404, detail="Report not found")

    @app.get("/reports/{session_id}/markdown", response_class=PlainTextResponse)
    async def get_report_markdown(session_id: str):
        """Markdown summary for a session (renders in browser tab)."""
        try:
            return load_report_markdown(session_id)
        except FileNotFoundError:
            raise HTTPException(status_code=404, detail="Report not found")

    @app.get("/reports/{session_id}/view", response_class=HTMLResponse)
    async def view_single_report(session_id: str):
        """Premium view for a single therapeutic report."""
        try:
            r = load_report(session_id)
        except Exception:
            raise HTTPException(status_code=404, detail="Report not found")
            
        sid = r.get("session_id", "N/A")
        initial = r.get("initial_stress", "—")
        final = r.get("final_stress", "—")
        
        try:
            i_val = int(initial)
            f_val = int(final)
            diff = i_val - f_val
            reduction = f"+{diff}" if diff > 0 else str(diff)
        except:
            reduction = "—"
            
        duration_s = r.get("duration_seconds") or 0
        duration_m = f"{int(duration_s // 60)}m {int(duration_s % 60)}s"
        
        # Format lists
        topics = "".join([f"<li>{t}</li>" for t in r.get("key_topics", [])])
        exercises = "".join([f"<li style='margin-bottom:8px'><strong>{str(e.get('exercise_type','')).title()}</strong><br><span style='font-size:0.8rem; color:#94a3b8'>Duration: {e.get('duration_seconds',0)}s | Rating: {e.get('effectiveness_rating',0)}/5</span></li>" for e in r.get("exercises", [])])
        
        insights_raw = r.get("insights", "No insights generated.")
        recs = r.get("recommendations", [])
        if isinstance(recs, list):
            recommendations_raw = "\n".join([f"- {item}" for item in recs]) if recs else "No recommendations provided."
        else:
            recommendations_raw = str(recs)
        
        html = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>Therapy Report | [[SID]]</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&family=JetBrains+Mono&display=swap" rel="stylesheet">
  <script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Inter', sans-serif;
      background: radial-gradient(circle at top right, #1e1b4b, #020617);
      color: #f8fafc;
      line-height: 1.6;
      padding: 3rem 1rem;
      min-height: 100vh;
    }
    .report-container {
      max-width: 900px;
      margin: 0 auto;
      background: rgba(15, 23, 42, 0.6);
      backdrop-filter: blur(24px);
      border: 1px solid rgba(255, 255, 255, 0.08);
      border-radius: 32px;
      padding: 4rem;
      box-shadow: 0 40px 100px -20px rgba(0, 0, 0, 0.7);
    }
    header {
      border-bottom: 1px solid rgba(255, 255, 255, 0.05);
      margin-bottom: 3.5rem;
      padding-bottom: 2rem;
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
    }
    .title-area h4 { color: #818cf8; text-transform: uppercase; font-size: 0.7rem; font-weight: 700; letter-spacing: 0.2em; margin-bottom: 0.75rem; }
    .title-area h1 { font-size: 1.5rem; font-family: 'JetBrains Mono', monospace; color: #fff; }
    .meta-badge { 
      background: rgba(255,255,255,0.05); 
      padding: 0.6rem 1.2rem; 
      border-radius: 99px; 
      font-size: 0.85rem; 
      color: #94a3b8;
      border: 1px solid rgba(255,255,255,0.05);
    }

    .stats-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 2rem;
      margin-bottom: 4rem;
    }
    .stat-card {
      background: rgba(255,255,255,0.02);
      padding: 2rem;
      border-radius: 24px;
      border: 1px solid rgba(255,255,255,0.04);
      transition: transform 0.3s;
    }
    .stat-card:hover { transform: translateY(-5px); border-color: rgba(139, 92, 246, 0.3); }
    .stat-label { color: #64748b; font-size: 0.75rem; font-weight: 600; margin-bottom: 0.75rem; text-transform: uppercase; letter-spacing: 0.05em; }
    .stat-value { font-size: 2.5rem; font-weight: 800; color: #fff; line-height: 1; }
    .stat-value.delta { background: linear-gradient(135deg, #4ade80, #22c55e); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }

    section { margin-bottom: 3.5rem; }
    h2 { font-size: 1.1rem; font-weight: 700; margin-bottom: 1.5rem; color: #fff; display: flex; align-items: center; gap: 0.75rem; }
    h2::before { content: ''; width: 4px; height: 1.2rem; background: #6366f1; border-radius: 4px; }

    .content-box {
      background: rgba(0,0,0,0.3);
      padding: 2rem;
      border-radius: 20px;
      border: 1px solid rgba(255,255,255,0.03);
      font-size: 1rem;
      color: #cbd5e1;
    }
    .markdown-body p { margin-bottom: 1.25rem; }
    .markdown-body ul { margin-left: 1.5rem; margin-bottom: 1.25rem; }
    .markdown-body li { margin-bottom: 0.5rem; }
    .markdown-body strong { color: #fff; }

    .grid-sections {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 2rem;
      margin-bottom: 3.5rem;
    }
    
    .plan-card {
      background: linear-gradient(135deg, rgba(99, 102, 241, 0.1), rgba(167, 139, 250, 0.1));
      border: 1px solid rgba(167, 139, 250, 0.2);
      border-radius: 24px;
      padding: 2.5rem;
      margin-bottom: 3rem;
    }
    .plan-card h2::before { background: #a78bfa; }

    .footer {
      margin-top: 5rem;
      text-align: center;
      padding-top: 2.5rem;
      border-top: 1px solid rgba(255,255,255,0.05);
    }
    .btn-back {
      padding: 0.75rem 2rem;
      background: rgba(255,255,255,0.05);
      border: 1px solid rgba(255,255,255,0.1);
      border-radius: 12px;
      color: #94a3b8;
      text-decoration: none;
      font-size: 0.9rem;
      font-weight: 600;
      transition: all 0.2s;
    }
    .btn-back:hover { background: rgba(255,255,255,0.1); color: #fff; border-color: rgba(255,255,255,0.2); }
  </style>
</head>
<body>
  <div class="report-container">
    <header>
      <div class="title-area">
        <h4>Diagnostic Review</h4>
        <h1>PATIENT: [[USER_NAME]]</h1>
        <p style="font-size: 0.8rem; color: #64748b; margin-top: 4px; font-family: 'JetBrains Mono'">Session: [[SID]]</p>
      </div>
      <div class="meta-badge">
        ⏱ [[DURATION]] Session
      </div>
    </header>

    <div class="stats-grid">
      <div class="stat-card">
        <div class="stat-label">Initial Stress</div>
        <div class="stat-value">[[INITIAL]]</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Final Stress</div>
        <div class="stat-value">[[FINAL]]</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Stress Shift</div>
        <div class="stat-value delta">[[REDUCTION]]</div>
      </div>
    </div>

    <section>
      <h2>Clinical Insights</h2>
      <div id="insights" class="content-box markdown-body"></div>
    </section>

    <section>
      <h2>Stress Lifecycle (Biofeedback)</h2>
      <div class="content-box" style="height: 300px; padding: 1.5rem;">
        <canvas id="stressChart"></canvas>
      </div>
    </section>

    <div class="grid-sections">
      <section class="stat-card" style="margin-bottom: 0;">
        <h2 style="margin-bottom: 1.5rem;">🥗 Lifestyle Plan</h2>
        <div id="lifestyle" class="markdown-body" style="font-size: 0.95rem; color: #cbd5e1;"></div>
      </section>
      <section class="stat-card" style="margin-bottom: 0;">
        <h2 style="margin-bottom: 1.5rem;">📈 Growth Strategy</h2>
        <div id="improvement" class="markdown-body" style="font-size: 0.95rem; color: #cbd5e1;"></div>
      </section>
    </div>

    <section>
      <h2>Follow-up Recommendations</h2>
      <div id="recommendations" class="content-box markdown-body"></div>
    </section>

    <div class="grid-sections">
      <section>
        <h2>Topics Explored</h2>
        <div class="content-box">
          <ul style="list-style: none; padding: 0;">
            [[TOPICS]]
          </ul>
        </div>
      </section>
      <section>
        <h2>Therapeutic Exercises</h2>
        <div class="content-box">
          <ul style="list-style: none; padding: 0;">
            [[EXERCISES]]
          </ul>
        </div>
      </section>
    </div>

    <div class="footer">
      <a href="/reports/view" class="btn-back">Return to History</a>
    </div>
  </div>

  <script>
    document.getElementById('insights').innerHTML = marked.parse([[INSIGHTS_JSON]]);
    document.getElementById('recommendations').innerHTML = marked.parse([[RECOMMENDATIONS_JSON]]);
    document.getElementById('lifestyle').innerHTML = marked.parse([[LIFESTYLE_JSON]]);
    document.getElementById('improvement').innerHTML = marked.parse([[IMPROVEMENT_JSON]]);

    // Chart.js - Stress Lifecycle
    const samples = [[SAMPLES_JSON]];
    const ctx = document.getElementById('stressChart').getContext('2d');
    new Chart(ctx, {
      type: 'line',
      data: {
        labels: samples.map(s => `Step ${s.t + 1}`),
        datasets: [{
          label: 'Stress Level',
          data: samples.map(s => s.v),
          borderColor: '#818cf8',
          backgroundColor: 'rgba(129, 140, 248, 0.1)',
          borderWidth: 3,
          tension: 0.4,
          fill: true,
          pointBackgroundColor: '#fff',
          pointBorderColor: '#818cf8',
          pointRadius: 4
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          y: { min: 1, max: 10, ticks: { color: '#64748b' }, grid: { color: 'rgba(255,255,255,0.05)' } },
          x: { ticks: { color: '#64748b' }, grid: { display: false } }
        }
      }
    });
  </script>
</body>
</html>""".replace("[[SID]]", sid).replace("[[USER_NAME]]", r.get('user_name', 'Anonymous')).replace(
            "[[DURATION]]", duration_m).replace("[[INITIAL]]", str(initial)).replace(
            "[[FINAL]]", str(final)).replace("[[REDUCTION]]", str(reduction)).replace(
            "[[INSIGHTS_JSON]]", json.dumps(insights_raw)).replace(
            "[[RECOMMENDATIONS_JSON]]", json.dumps(recommendations_raw)).replace(
            "[[LIFESTYLE_JSON]]", json.dumps(r.get('lifestyle_plan', 'No specific lifestyle changes discussed.'))).replace(
            "[[IMPROVEMENT_JSON]]", json.dumps(r.get('improvement_plan', 'No improvement strategy generated yet.'))).replace(
            "[[TOPICS]]", topics or "<li><span style='color:#64748b'>No topics logged.</span></li>").replace(
            "[[EXERCISES]]", exercises or "<li><span style='color:#64748b'>No exercises performed.</span></li>").replace(
            "[[SAMPLES_JSON]]", json.dumps([{'t': i, 'v': s.get('stress_level', 5)} for i, s in enumerate(r.get('mood_samples', []))]))
        return html

    return app


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    logger.info("=" * 60)
    logger.info("🧘 DR. CALM — AI STRESS RELIEF THERAPIST")
    logger.info("=" * 60)

    # agent_idle_timeout=0: Disable automatic leaving so the agent stays for the demo
    launcher = AgentLauncher(
        create_agent=create_agent, 
        join_call=join_call,
        agent_idle_timeout=0
    )
    logger.info("✓ Agent launcher created (Idle timeout disabled)")

    options = ServeOptions(get_current_user=get_current_user_override)
    app = create_fastapi_app(launcher, options)
    options.fast_api = app

    runner = Runner(launcher, serve_options=options)
    logger.info("✓ Runner configured — starting on port 8080")
    runner.cli()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        logger.info("Shutting down gracefully...")
        sys.exit(0)
    except Exception as exc:
        logger.error("Fatal error: %s", exc, exc_info=True)
        sys.exit(1)
