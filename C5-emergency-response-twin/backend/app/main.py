"""FastAPI app: REST + WebSocket fan-out of the twin loop."""

from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import ROOT, settings
from .schemas import ClientCommand
from .simulation.loop import SCENARIOS, TwinLoop

loop = TwinLoop("stemi")
clients: set[WebSocket] = set()
broadcast_lock = asyncio.Lock()


async def ticker() -> None:
    dt = 1.0 / settings.tick_hz
    while True:
        tick = loop.tick(dt)
        payload = tick.model_dump()
        dead: list[WebSocket] = []
        async with broadcast_lock:
            sockets = list(clients)
        for ws in sockets:
            try:
                await ws.send_text(json.dumps(payload))
            except Exception:
                dead.append(ws)
        if dead:
            async with broadcast_lock:
                for ws in dead:
                    clients.discard(ws)
        await asyncio.sleep(dt)


@asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(ticker())
    yield
    task.cancel()


app = FastAPI(title="Emergency Response Twin", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins + ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "cnn_ready": loop.ecg.cnn_ready}


@app.get("/api/scenarios")
def scenarios() -> dict:
    return SCENARIOS


@app.get("/api/snapshot")
def snapshot() -> dict:
    return loop.tick(0.0).model_dump()


@app.post("/api/command")
def command(cmd: ClientCommand) -> dict:
    loop.command(cmd.action, speed=cmd.speed, scenario_id=cmd.scenario_id)
    return {"ok": True, "running": loop.timeline.running, "speed": loop.timeline.speed}


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    async with broadcast_lock:
        clients.add(ws)
    try:
        await ws.send_text(json.dumps(loop.tick(0.0).model_dump()))
        while True:
            raw = await ws.receive_text()
            try:
                data = json.loads(raw)
                cmd = ClientCommand.model_validate(data)
                loop.command(cmd.action, speed=cmd.speed, scenario_id=cmd.scenario_id)
            except Exception:
                continue
    except WebSocketDisconnect:
        pass
    finally:
        async with broadcast_lock:
            clients.discard(ws)


# Serve the production frontend build when present (single-container deploys).
_FRONTEND_DIST = ROOT / "frontend" / "dist"
if _FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=str(_FRONTEND_DIST), html=True), name="frontend")
