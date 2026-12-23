"""
Phase 6: FastAPI Dashboard for Solar Panel Cleaning Robot Telemetry.
Run: uvicorn dashboard.app:app --reload
"""

import json
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

app = FastAPI(title="Solar Panel Cleaning Robot Dashboard")
LOG_PATH = Path("logs/mission_log.json")


@app.get("/api/metrics")
def get_metrics():
    if not LOG_PATH.exists():
        return {"error": "Run demo.py first to generate logs/mission_log.json"}
    return json.loads(LOG_PATH.read_text())


@app.get("/", response_class=HTMLResponse)
def index():
    return """
    <!DOCTYPE html>
    <html>
    <head><title>Solar Cleaning Robot Dashboard</title>
    <style>
      body { font-family: system-ui, sans-serif; margin: 2rem; background: #0f172a; color: #e2e8f0; }
      .card { background: #1e293b; padding: 1.25rem; border-radius: 8px; margin-bottom: 1rem; }
      pre { background: #020617; padding: 1rem; border-radius: 6px; overflow-x: auto; }
    </style>
    </head>
    <body>
      <h1>Autonomous Solar Panel Cleaning Robot</h1>
      <div class="card">
        <h3>Latest Mission Telemetry (<code>logs/mission_log.json</code>)</h3>
        <pre id="out">Loading...</pre>
      </div>
      <script>
        fetch('/api/metrics').then(r => r.json()).then(d => {
          document.getElementById('out').textContent = JSON.stringify(d, null, 2);
        });
      </script>
    </body>
    </html>
    """
