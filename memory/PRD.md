# RSJ-V3 Kernel Interface - PRD

## Original Problem Statement
Build a multi-frame PWA boilerplate (RSJ-V3 Kernel Interface) with iframe-based pane layout, inter-frame postMessage communication, PWA service worker, draggable dividers, and kernel terminal UI. Then extend with WebSocket real-time event bus, backend-powered terminal commands, and additional frames (logs viewer, metrics panel).

## Architecture
- **Frontend**: React CRA serving static PWA files from `public/` directory
- **Backend**: FastAPI with WebSocket event bus, REST APIs, background tasks
- **Database**: MongoDB for jobs, logs, and metrics persistence
- **Real-time**: WebSocket at `/api/ws/events` broadcasts job updates, log entries, metrics
- **PWA Shell**: `public/index.html` - main frame host with 3 panes

## File Structure
```
backend/
  server.py              - FastAPI: WebSocket bus, terminal exec, jobs CRUD, logs, metrics
  .env                   - MONGO_URL, DB_NAME

frontend/public/
  index.html             - PWA shell (frame host, message broker, dividers)
  manifest.json          - PWA manifest
  sw.js                  - Service worker (cache v2 with all frames)
  icons/icon-192.png     - PWA icon
  icons/icon-512.png     - PWA icon
  frames/
    terminal.html        - Kernel terminal wired to backend API
    agent.html           - Agent orchestrator with WebSocket live updates
    logs.html            - Real-time log viewer with level filters
    metrics.html         - System metrics dashboard with CPU chart
```

## What's Been Implemented

### Phase 1 (2026-01-30) - PWA Boilerplate
- PWA shell with 3-pane layout (terminal, agent, extra slot)
- Draggable horizontal & vertical dividers
- Inter-frame postMessage communication broker
- Service worker with cache-first strategy
- Functional terminal with local commands
- Agent orchestrator monitor with sample job pipeline

### Phase 2 (2026-01-30) - WebSocket Event Bus + New Frames
- **WebSocket Event Bus** (`/api/ws/events`): Real-time bidirectional communication
  - Auto-broadcasts job updates, log entries, and metrics to all connected clients
  - Supports JOB_ACTION commands (advance, reset, create) from clients
- **Backend Terminal API** (`POST /api/terminal/exec`): 12 commands (status, jobs, logs, metrics, advance, reset, newjob, ws-status, echo, version, ping, help)
- **Jobs API**: CRUD with auto-advance job simulator (8-15s intervals)
- **Logs API**: GET/POST with real-time WebSocket streaming
- **Metrics API**: Live psutil-based system metrics + history with 5s collection interval
- **Log Viewer Frame** (`frames/logs.html`): Real-time log stream, level filters (All/Info/Warn/Error/Debug), auto-scroll, log rate counter
- **Metrics Panel** (`frames/metrics.html`): CPU/Memory gauges with color-coded bars, WS client count, job count, CPU history chart (canvas), disk/network/process stats
- **Agent Frame Enhanced**: WebSocket LIVE badge, +New Job/Clear Done toolbar, per-job Advance/Reset buttons
- **Frame Swap Updated**: Cycles through Logs -> Metrics -> Agent Mirror -> Terminal Mirror

## Testing Status
- Iteration 1: Backend 100%, Frontend 95%
- Iteration 2: Backend 100%, Frontend 100%

## Backlog
- P1: User authentication for WebSocket connections
- P2: Keyboard shortcuts for pane focus/resize
- P2: Persistent frame layout preferences
- P3: Theme customization (color schemes beyond matrix green)
- P3: Export logs/metrics as CSV
