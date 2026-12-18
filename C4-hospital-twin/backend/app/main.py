"""
FastAPI entrypoint for the Hospital Digital Twin Simulation Dashboard.

Responsibilities:
  * serve the REST API + WebSocket feed (see app/api/routes.py)
  * serve the static frontend (the 3D digital twin + charts dashboard)
  * on startup: train the AI models and auto-start the simulation clock
  * run a background task that broadcasts the live snapshot to every
    connected WebSocket client at a fixed cadence

Run locally with:  uvicorn app.main:app --reload --port 8000
Then open:          http://localhost:8000
"""
from __future__ import annotations

import asyncio
import logging

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.ai.manager import ai_manager
from app.api.routes import router as api_router
from app.api.websocket_manager import manager as ws_manager
from app.config import ALLOWED_ORIGINS, FRONTEND_DIR, WS_BROADCAST_INTERVAL_SECONDS
from app.runtime import runner, state

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("hospital-digital-twin")

app = FastAPI(
    title="Hospital Digital Twin Simulation Dashboard",
    description=(
        "AI for Health course project — a simulated hospital metaverse "
        "environment combining a discrete-event digital twin (ICU / ER / "
        "Surgery / General Ward occupancy and patient flow) with AI "
        "forecasting, anomaly detection and resource-allocation support."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)

_broadcast_task: asyncio.Task | None = None


@app.on_event("startup")
async def on_startup() -> None:
    logger.info("Training AI models (forecasting + anomaly detection) on synthetic history...")
    ai_manager.train_all(runner.hospital)
    logger.info("AI models ready.")

    runner.start()
    logger.info("Simulation clock started.")

    global _broadcast_task
    _broadcast_task = asyncio.create_task(_broadcast_loop())


@app.on_event("shutdown")
async def on_shutdown() -> None:
    runner.shutdown()
    if _broadcast_task:
        _broadcast_task.cancel()


async def _broadcast_loop() -> None:
    while True:
        snapshot = state.get_snapshot()
        if snapshot is not None:
            await ws_manager.broadcast(snapshot)
        await asyncio.sleep(WS_BROADCAST_INTERVAL_SECONDS)


@app.websocket("/ws/live")
async def websocket_live(websocket: WebSocket) -> None:
    await ws_manager.connect(websocket)
    try:
        snapshot = state.get_snapshot()
        if snapshot is not None:
            await websocket.send_json(snapshot)
        while True:
            # We don't expect inbound messages, but keep the connection
            # alive and responsive to client-initiated pings/closes.
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await ws_manager.disconnect(websocket)


@app.get("/api/health")
def health():
    return {"status": "ok", "ai_ready": ai_manager.ready, "simulation_running": runner.is_running}


# --- Static frontend -------------------------------------------------------
# Serves the single-page dashboard (index.html + js/css) directly from
# FastAPI so the whole project runs from one command / one container.
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
