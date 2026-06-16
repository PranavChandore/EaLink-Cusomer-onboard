"""
app/main.py
===========
FastAPI entrypoint with WebSocket for live execution updates.
"""

import json
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from .config import settings
from .database import init_db
from .routers import auth, customers, executions, workflows, reports, ai_command, data_explorer


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: initialize DB tables, recover stale runs, start job worker."""
    logger.info("🚀 EarthLink Automation Platform starting...")
    await init_db()
    from app.core.startup_tasks import run_schema_migrations, recover_stale_executions
    await run_schema_migrations()
    recovered = await recover_stale_executions()
    if recovered:
        logger.warning(f"[Startup] Recovered {recovered} stale RUNNING execution(s)")
    logger.info("✅ Database initialized")

    arq_worker_task = None
    from app.redis_client import is_redis_mock
    if not is_redis_mock():
        try:
            from arq.worker import Worker
            from app.jobs.worker import WorkerSettings
            worker = Worker(
                functions=WorkerSettings.functions,
                redis_settings=WorkerSettings.redis_settings,
                max_jobs=WorkerSettings.max_jobs,
                job_timeout=WorkerSettings.job_timeout,
                keep_result=WorkerSettings.keep_result,
            )
            arq_worker_task = asyncio.create_task(worker.async_run())
            logger.info("[Queue] ARQ worker started (embedded)")
        except Exception as exc:
            logger.warning(f"[Queue] Could not start ARQ worker ({exc}) — using in-process tasks")

    yield

    if arq_worker_task:
        arq_worker_task.cancel()
        try:
            await arq_worker_task
        except asyncio.CancelledError:
            pass
    logger.info("👋 Shutting down...")


app = FastAPI(
    title="EarthLink Automation Platform",
    description="Bulk API Execution Platform for EarthLink Operations",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(auth.router)
app.include_router(customers.router)
app.include_router(executions.router)
app.include_router(workflows.router)
app.include_router(reports.router)
app.include_router(ai_command.router)
app.include_router(data_explorer.router)


# ─── WebSocket — Live Execution Updates ───────────────────────────────────────

class ConnectionManager:
    def __init__(self):
        self._connections: dict[str, list[WebSocket]] = {}

    async def connect(self, execution_id: str, ws: WebSocket):
        await ws.accept()
        self._connections.setdefault(execution_id, []).append(ws)
        logger.info(f"[WS] Client connected to execution {execution_id}")

    def disconnect(self, execution_id: str, ws: WebSocket):
        if execution_id in self._connections:
            self._connections[execution_id].discard(ws) if hasattr(self._connections[execution_id], 'discard') else None
            try:
                self._connections[execution_id].remove(ws)
            except ValueError:
                pass

    async def broadcast(self, execution_id: str, message: dict):
        dead = []
        for ws in self._connections.get(execution_id, []):
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(execution_id, ws)


manager = ConnectionManager()


@app.websocket("/ws/executions/{execution_id}")
async def execution_websocket(websocket: WebSocket, execution_id: str):
    """
    Subscribe to live updates for an execution.
    Bridges Redis pub/sub → WebSocket.
    """
    await manager.connect(execution_id, websocket)
    from app.redis_client import get_redis

    try:
        r = await get_redis()
        pubsub = r.pubsub()
        await pubsub.subscribe(f"execution:{execution_id}")

        async def redis_listener():
            async for msg in pubsub.listen():
                if msg["type"] == "message":
                    try:
                        data = json.loads(msg["data"])
                        await manager.broadcast(execution_id, data)
                        if data.get("type") in ("execution.completed", "execution.failed", "execution.aborted"):
                            break
                    except Exception as e:
                        logger.warning(f"[WS] Message parse error: {e}")

        async def keep_alive():
            try:
                while True:
                    await websocket.receive_text()
            except WebSocketDisconnect:
                pass

        redis_task = asyncio.create_task(redis_listener())
        keep_alive_task = asyncio.create_task(keep_alive())

        done, pending = await asyncio.wait(
            [redis_task, keep_alive_task],
            return_when=asyncio.FIRST_COMPLETED
        )

        for task in pending:
            task.cancel()

        await pubsub.unsubscribe(f"execution:{execution_id}")
    except Exception as e:
        logger.warning(f"[WS] Error: {e}")
    finally:
        manager.disconnect(execution_id, websocket)



@app.get("/health")
async def health():
    return {"status": "ok", "service": "EarthLink Automation Platform"}


@app.get("/api/operations")
async def get_operations():
    """Return the full operations registry."""
    import json, os
    ops_file = os.path.join(os.path.dirname(__file__), "api_definitions/operations.json")
    with open(ops_file) as f:
        return json.load(f)
