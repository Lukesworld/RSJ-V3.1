from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import os
import asyncio
import json
import psutil
import platform
import random
from datetime import datetime, timezone
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

app = FastAPI(title="RSJ-V3 API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# MongoDB
mongo_client = MongoClient(os.environ.get("MONGO_URL"))
db = mongo_client[os.environ.get("DB_NAME")]
logs_col = db["logs"]
jobs_col = db["jobs"]
metrics_col = db["metrics"]


# ─── WebSocket Connection Manager ──────────────────────────────────
class ConnectionManager:
    def __init__(self):
        self.connections: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.connections.append(ws)

    def disconnect(self, ws: WebSocket):
        if ws in self.connections:
            self.connections.remove(ws)

    async def broadcast(self, message: dict):
        dead = []
        for ws in self.connections:
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)

    @property
    def count(self):
        return len(self.connections)


manager = ConnectionManager()


# ─── Seed demo jobs ────────────────────────────────────────────────
DEMO_JOBS = [
    {
        "id": "JOB#01",
        "name": "Draft SAT Application",
        "status": "running",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "steps": [
            {"name": "parse_instructions", "state": "done"},
            {"name": "legal_research_step", "state": "active"},
            {"name": "draft_documents", "state": "pending"},
            {"name": "review_documents", "state": "pending"},
            {"name": "stage_filing", "state": "pending"},
        ],
    },
    {
        "id": "JOB#02",
        "name": "Contract Review Pipeline",
        "status": "pending",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "steps": [
            {"name": "ingest_document", "state": "pending"},
            {"name": "clause_extraction", "state": "pending"},
            {"name": "risk_analysis", "state": "pending"},
            {"name": "summary_generation", "state": "pending"},
        ],
    },
]


def seed_jobs():
    if jobs_col.count_documents({}) == 0:
        for job in DEMO_JOBS:
            jobs_col.insert_one({**job})


seed_jobs()


def push_log(level: str, source: str, message: str):
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "source": source,
        "message": message,
    }
    logs_col.insert_one({**entry})
    return entry


# ─── Health ────────────────────────────────────────────────────────
@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": "rsj-v3-kernel",
        "ws_connections": manager.count,
    }


# ─── WebSocket Event Bus ──────────────────────────────────────────
@app.websocket("/api/ws/events")
async def websocket_events(ws: WebSocket):
    await manager.connect(ws)
    push_log("info", "ws", f"Client connected (total: {manager.count})")
    try:
        # Send current job state on connect
        jobs = list(jobs_col.find({}, {"_id": 0}))
        await ws.send_json({"type": "INIT_JOBS", "jobs": jobs})

        while True:
            data = await ws.receive_text()
            msg = json.loads(data)

            # Client can push commands back through WS
            if msg.get("type") == "JOB_ACTION":
                action = msg.get("action")
                job_id = msg.get("job_id")
                if action == "advance":
                    await advance_job(job_id)
                elif action == "reset":
                    await reset_job(job_id)
                elif action == "create":
                    await create_demo_job(msg.get("job"))
            elif msg.get("type") == "LOG":
                entry = push_log(
                    msg.get("level", "info"),
                    msg.get("source", "client"),
                    msg.get("message", ""),
                )
                await manager.broadcast({
                    "type": "LOG_ENTRY",
                    "entry": {k: v for k, v in entry.items() if k != "_id"},
                })

    except WebSocketDisconnect:
        manager.disconnect(ws)
        push_log("info", "ws", f"Client disconnected (total: {manager.count})")
    except Exception:
        manager.disconnect(ws)


async def advance_job(job_id: str):
    """Advance the next pending step to active, current active to done."""
    job = jobs_col.find_one({"id": job_id}, {"_id": 0})
    if not job:
        return

    steps = job["steps"]
    changed = False

    # Find current active step and move it to done
    for i, s in enumerate(steps):
        if s["state"] == "active":
            steps[i]["state"] = "done"
            # Advance next pending to active
            if i + 1 < len(steps) and steps[i + 1]["state"] == "pending":
                steps[i + 1]["state"] = "active"
            changed = True
            break

    if not changed:
        # No active step - activate first pending
        for i, s in enumerate(steps):
            if s["state"] == "pending":
                steps[i]["state"] = "active"
                changed = True
                break

    # Check if all done
    all_done = all(s["state"] == "done" for s in steps)
    new_status = "done" if all_done else "running"

    jobs_col.update_one(
        {"id": job_id},
        {"$set": {"steps": steps, "status": new_status}},
    )

    updated = jobs_col.find_one({"id": job_id}, {"_id": 0})
    push_log("info", "orchestrator", f"Job {job_id} step advanced")
    await manager.broadcast({"type": "JOB_UPDATE", "job": updated})


async def reset_job(job_id: str):
    """Reset all steps to pending, first to active."""
    job = jobs_col.find_one({"id": job_id}, {"_id": 0})
    if not job:
        return

    steps = job["steps"]
    for i, s in enumerate(steps):
        steps[i]["state"] = "active" if i == 0 else "pending"

    jobs_col.update_one(
        {"id": job_id},
        {"$set": {"steps": steps, "status": "running"}},
    )

    updated = jobs_col.find_one({"id": job_id}, {"_id": 0})
    push_log("info", "orchestrator", f"Job {job_id} reset")
    await manager.broadcast({"type": "JOB_UPDATE", "job": updated})


async def create_demo_job(job_data: dict = None):
    """Create a new demo job."""
    job_count = jobs_col.count_documents({})
    new_id = f"JOB#{job_count + 1:02d}"

    if job_data:
        job_data["id"] = new_id
        job_data["created_at"] = datetime.now(timezone.utc).isoformat()
    else:
        task_names = [
            "System Audit", "Data Migration", "Security Scan",
            "Model Training", "Report Generation", "Index Rebuild",
        ]
        step_pools = [
            "init", "validate", "process", "transform", "verify",
            "commit", "cleanup", "notify", "archive",
        ]
        num_steps = random.randint(3, 6)
        chosen_steps = random.sample(step_pools, num_steps)
        job_data = {
            "id": new_id,
            "name": random.choice(task_names),
            "status": "running",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "steps": [
                {"name": s, "state": "active" if i == 0 else "pending"}
                for i, s in enumerate(chosen_steps)
            ],
        }

    jobs_col.insert_one({**job_data})
    clean = {k: v for k, v in job_data.items() if k != "_id"}
    push_log("info", "orchestrator", f"New job created: {new_id}")
    await manager.broadcast({"type": "JOB_UPDATE", "job": clean})


# ─── Jobs REST API ─────────────────────────────────────────────────
@app.get("/api/jobs")
def get_jobs():
    return list(jobs_col.find({}, {"_id": 0}))


@app.post("/api/jobs/{job_id}/advance")
async def api_advance_job(job_id: str):
    await advance_job(job_id)
    job = jobs_col.find_one({"id": job_id}, {"_id": 0})
    return job or {"error": "not found"}


@app.post("/api/jobs/{job_id}/reset")
async def api_reset_job(job_id: str):
    await reset_job(job_id)
    job = jobs_col.find_one({"id": job_id}, {"_id": 0})
    return job or {"error": "not found"}


@app.post("/api/jobs/create")
async def api_create_job():
    await create_demo_job()
    return {"status": "created"}


# ─── Terminal Exec API ─────────────────────────────────────────────
class TerminalCmd(BaseModel):
    command: str
    args: Optional[str] = ""


@app.post("/api/terminal/exec")
async def terminal_exec(cmd: TerminalCmd):
    c = cmd.command.lower().strip()
    a = cmd.args.strip() if cmd.args else ""

    push_log("info", "terminal", f"exec: {c} {a}")

    if c == "status":
        mem = psutil.virtual_memory()
        cpu = psutil.cpu_percent(interval=0.1)
        return {
            "output": [
                "KERNEL STATUS:",
                f"  Platform:  {platform.system()} {platform.release()}",
                f"  CPU:       {cpu}%",
                f"  Memory:    {mem.used // (1024*1024)}MB / {mem.total // (1024*1024)}MB ({mem.percent}%)",
                f"  Disk:      {psutil.disk_usage('/').percent}% used",
                f"  WS Clients:{manager.count}",
                f"  Jobs:      {jobs_col.count_documents({})}",
                f"  Logs:      {logs_col.count_documents({})}",
                f"  Uptime:    {_format_uptime()}",
            ],
        }
    elif c == "jobs":
        jobs = list(jobs_col.find({}, {"_id": 0}))
        lines = ["ACTIVE JOBS:"]
        for j in jobs:
            done_count = sum(1 for s in j["steps"] if s["state"] == "done")
            total = len(j["steps"])
            lines.append(f"  {j['id']} [{j['status']}] {j['name']} ({done_count}/{total} steps)")
        if not jobs:
            lines.append("  No active jobs")
        return {"output": lines}
    elif c == "logs":
        n = int(a) if a.isdigit() else 10
        entries = list(logs_col.find({}, {"_id": 0}).sort("timestamp", -1).limit(n))
        entries.reverse()
        lines = [f"LAST {len(entries)} LOG ENTRIES:"]
        for e in entries:
            ts = e.get("timestamp", "?")[:19]
            lines.append(f"  [{ts}] [{e.get('level','?').upper():5s}] {e.get('source','?')}: {e.get('message','')}")
        return {"output": lines}
    elif c == "metrics":
        cpu = psutil.cpu_percent(interval=0.1)
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage("/")
        net = psutil.net_io_counters()
        return {
            "output": [
                "SYSTEM METRICS:",
                f"  CPU Usage:      {cpu}%",
                f"  Mem Used:       {mem.used // (1024*1024)}MB",
                f"  Mem Available:  {mem.available // (1024*1024)}MB",
                f"  Disk Used:      {disk.percent}%",
                f"  Net Sent:       {net.bytes_sent // 1024}KB",
                f"  Net Recv:       {net.bytes_recv // 1024}KB",
                f"  Processes:      {len(psutil.pids())}",
            ],
        }
    elif c == "advance":
        job_id = a or "JOB#01"
        await advance_job(job_id)
        return {"output": [f"Advanced job {job_id}"]}
    elif c == "reset":
        job_id = a or "JOB#01"
        await reset_job(job_id)
        return {"output": [f"Reset job {job_id}"]}
    elif c == "newjob":
        await create_demo_job()
        return {"output": ["Created new demo job"]}
    elif c == "ws-status":
        return {
            "output": [
                "WEBSOCKET BUS STATUS:",
                f"  Active connections: {manager.count}",
                "  Endpoint: /api/ws/events",
            ],
        }
    elif c == "help":
        return {
            "output": [
                "KERNEL COMMANDS (backend-executed):",
                "  status         System status (CPU, memory, disk)",
                "  jobs           List active orchestrator jobs",
                "  logs [n]       Show last n log entries (default 10)",
                "  metrics        Live system metrics",
                "  advance [id]   Advance job step (default JOB#01)",
                "  reset [id]     Reset job steps (default JOB#01)",
                "  newjob         Create a new demo job",
                "  ws-status      WebSocket bus status",
                "  echo [msg]     Echo a message",
                "  clear          Clear terminal output",
                "  ping           Test inter-frame messaging",
                "  version        Version info",
                "  help           This help",
            ],
        }
    elif c == "echo":
        return {"output": [a]}
    elif c == "version":
        return {
            "output": [
                "RSJ-V3 Kernel v3.1.0",
                f"Build: {datetime.now(timezone.utc).strftime('%Y-%m-%d')}",
                f"Runtime: Python/{platform.python_version()} FastAPI",
                f"Platform: {platform.system()} {platform.machine()}",
            ],
        }
    elif c == "ping":
        return {"output": ["PONG from kernel backend"]}
    else:
        return {"output": [f"command not found: {c}"], "error": True}


def _format_uptime():
    try:
        boot = psutil.boot_time()
        delta = datetime.now().timestamp() - boot
        h = int(delta // 3600)
        m = int((delta % 3600) // 60)
        return f"{h}h {m}m"
    except Exception:
        return "N/A"


# ─── Logs API ──────────────────────────────────────────────────────
@app.get("/api/logs")
def get_logs(limit: int = 50, level: str = ""):
    query = {}
    if level:
        query["level"] = level
    entries = list(logs_col.find(query, {"_id": 0}).sort("timestamp", -1).limit(limit))
    entries.reverse()
    return entries


class LogEntry(BaseModel):
    level: str = "info"
    source: str = "api"
    message: str


@app.post("/api/logs")
async def post_log(entry: LogEntry):
    log = push_log(entry.level, entry.source, entry.message)
    clean = {k: v for k, v in log.items() if k != "_id"}
    await manager.broadcast({"type": "LOG_ENTRY", "entry": clean})
    return clean


# ─── Metrics API ───────────────────────────────────────────────────
@app.get("/api/metrics")
def get_metrics():
    cpu = psutil.cpu_percent(interval=0.1)
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    net = psutil.net_io_counters()
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "cpu_percent": cpu,
        "memory_used_mb": mem.used // (1024 * 1024),
        "memory_total_mb": mem.total // (1024 * 1024),
        "memory_percent": mem.percent,
        "disk_percent": disk.percent,
        "net_sent_kb": net.bytes_sent // 1024,
        "net_recv_kb": net.bytes_recv // 1024,
        "process_count": len(psutil.pids()),
        "ws_connections": manager.count,
        "job_count": jobs_col.count_documents({}),
        "log_count": logs_col.count_documents({}),
    }


@app.get("/api/metrics/history")
def get_metrics_history(limit: int = 30):
    return list(metrics_col.find({}, {"_id": 0}).sort("timestamp", -1).limit(limit))


# ─── Background: Metrics Collector ─────────────────────────────────
async def metrics_collector():
    """Collect metrics every 5 seconds and broadcast via WS."""
    while True:
        await asyncio.sleep(5)
        try:
            cpu = psutil.cpu_percent(interval=0.1)
            mem = psutil.virtual_memory()
            snapshot = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "cpu_percent": cpu,
                "memory_percent": mem.percent,
                "memory_used_mb": mem.used // (1024 * 1024),
                "ws_connections": manager.count,
                "job_count": jobs_col.count_documents({}),
            }
            metrics_col.insert_one({**snapshot})
            # Keep only last 500 snapshots
            count = metrics_col.count_documents({})
            if count > 500:
                oldest = list(metrics_col.find({}, {"_id": 1}).sort("timestamp", 1).limit(count - 500))
                if oldest:
                    metrics_col.delete_many({"_id": {"$in": [o["_id"] for o in oldest]}})

            broadcast_snap = {k: v for k, v in snapshot.items() if k != "_id"}
            await manager.broadcast({"type": "METRICS", **broadcast_snap})
        except Exception:
            pass


# ─── Background: Job Simulator ─────────────────────────────────────
async def job_simulator():
    """Automatically advance running jobs every 8-15 seconds for demo."""
    while True:
        await asyncio.sleep(random.randint(8, 15))
        try:
            running = list(jobs_col.find({"status": "running"}, {"_id": 0}))
            if running:
                job = random.choice(running)
                has_active = any(s["state"] == "active" for s in job["steps"])
                has_pending = any(s["state"] == "pending" for s in job["steps"])
                if has_active or has_pending:
                    await advance_job(job["id"])
        except Exception:
            pass


@app.on_event("startup")
async def startup():
    push_log("info", "kernel", "RSJ-V3 Kernel started")
    asyncio.create_task(metrics_collector())
    asyncio.create_task(job_simulator())
