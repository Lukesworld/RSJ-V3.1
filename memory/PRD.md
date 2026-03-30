# RSJ-V3 Kernel Interface - PRD

## Original Problem Statement
Build a multi-frame PWA boilerplate (RSJ-V3 Kernel Interface) with five files: shell (index.html), service worker (sw.js), manifest (manifest.json), and two child frames (terminal.html, agent.html). Features include iframe-based pane layout, draggable dividers, inter-frame postMessage communication, PWA service worker, frame swap slot, and kernel terminal UI.

## Architecture
- **Frontend**: React CRA serving static PWA files from `public/` directory
- **Backend**: Minimal FastAPI with health endpoint
- **PWA Shell**: `public/index.html` - main frame host with 3 panes
- **Service Worker**: `public/sw.js` - cache-first strategy, message relay broker
- **Child Frames**: `public/frames/terminal.html`, `public/frames/agent.html`

## File Structure
```
frontend/public/
  index.html          - PWA shell (frame host)
  manifest.json       - PWA manifest
  sw.js               - Service worker
  icons/icon-192.png  - PWA icon 192x192
  icons/icon-512.png  - PWA icon 512x512
  frames/
    terminal.html     - Kernel terminal with command history
    agent.html        - Agent orchestrator monitor
```

## What's Been Implemented (2026-01-30)
- PWA shell with 3-pane layout (terminal, agent, matter pipeline)
- Draggable horizontal & vertical dividers
- Inter-frame postMessage communication broker
- Service worker with cache-first strategy and message relay
- Functional terminal with commands: help, status, clear, ping, jobs, echo, version
- Agent orchestrator monitor with sample job pipeline
- Frame swap slot (cycles through blank, agent, terminal)
- PWA install prompt, live clock, status bars
- Generated PWA icons (192x192, 512x512)

## Testing Status
- Backend: 100% pass
- Frontend: 95% pass (all core features working)

## Backlog
- P1: WebSocket integration for live orchestrator events
- P1: Real terminal command execution via backend API
- P2: Additional child frames (logs viewer, metrics dashboard)
- P2: Keyboard shortcuts for pane focus/resize
- P3: Theme customization (color schemes beyond matrix green)
