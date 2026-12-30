"""FastAPI app: WebSocket /ws streams ticks; REST /api/* takes actions.

Run from backend/:  python -m uvicorn thumper.server:app --reload --port 8000
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ProcessPoolExecutor
import logging
import os
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import config
from .ledger.anomaly import detect
from .sim.world import World

log = logging.getLogger("thumper")


class Runner:
    def __init__(self) -> None:
        self.world = World(seed=config.DEFAULT_SEED)
        self.clients: set[WebSocket] = set()
        self.paused = False
        self._audited_size = 0
        self._audited_tick = -(10**9)
        self._audit_task: asyncio.Task | None = None
        self._pool: ProcessPoolExecutor | None = None

    async def broadcast(self, message: dict) -> None:
        for ws in list(self.clients):
            try:
                await ws.send_json(message)
            except Exception:
                self.clients.discard(ws)

    async def audit(self) -> None:
        """Run the (slow, ~0.3 s) anomaly detector in a worker PROCESS: a thread would still
        hold Python's interpreter lock and stall the tick loop while scikit-learn works."""
        world = self.world
        entries = list(world.ledger.entries)
        if self._pool is None:
            self._pool = ProcessPoolExecutor(max_workers=1)
        try:
            flags = await asyncio.get_running_loop().run_in_executor(self._pool, detect, entries)
        except Exception:
            log.exception("anomaly detection failed")
            return
        if world is self.world:  # ignore results for a world that was reset meanwhile
            world.apply_flags(flags)

    def maybe_audit(self) -> None:
        """New records get audited within AUDIT_EVERY ticks; a sabotage (size -1) at once."""
        size, tick = len(self.world.ledger.entries), self.world.tick
        recent = tick - self._audited_tick < config.AUDIT_EVERY and self._audited_size >= 0
        if size == self._audited_size or recent or (self._audit_task and not self._audit_task.done()):
            return
        self._audited_size, self._audited_tick = size, tick
        self._audit_task = asyncio.create_task(self.audit())

    async def loop(self) -> None:
        loop = asyncio.get_running_loop()
        while True:
            started = loop.time()
            if not self.paused:
                try:
                    self.world.step()
                    self.maybe_audit()
                    message = self.world.tick_message()
                    self.world.clear_events()
                    await self.broadcast(message)
                except Exception:
                    log.exception("tick %s failed", self.world.tick)
            # Keep a steady 5 ticks a second: sleep only what's left after this tick's work.
            await asyncio.sleep(max(0.0, config.TICK_SECONDS - (loop.time() - started)))


runner = Runner()


@asynccontextmanager
async def lifespan(_: FastAPI):
    task = None if os.environ.get("THUMPER_NO_LOOP") == "1" else asyncio.create_task(runner.loop())
    yield
    if runner._pool:
        runner._pool.shutdown(cancel_futures=True)
    if task:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="Thumper", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    # Local dev, plus any deployed frontend listed in THUMPER_CORS_ORIGINS (comma-separated),
    # e.g. THUMPER_CORS_ORIGINS=https://thumper.vercel.app
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_origins=[o.strip() for o in os.environ.get("THUMPER_CORS_ORIGINS", "").split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ThumperIn(BaseModel):
    x: int
    y: int


class DroughtIn(BaseModel):
    factor: float = Field(0.5, gt=0, le=1.0, description="share of normal water supply; 1 ends the drought")


class SabotageIn(BaseModel):
    index: int
    amount: float
    rehash: bool = False
    rewrite: bool = False  # insider rewrite: recompute every hash after the edit


class ResetIn(BaseModel):
    seed: int | None = None


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "tick": runner.world.tick, "model": runner.world.model.name}


@app.get("/api/state")
def state() -> dict:
    return {**runner.world.init_message(), "paused": runner.paused}


@app.post("/api/thumper")
def drop_thumper(body: ThumperIn) -> dict:
    try:
        return runner.world.drop_thumper(body.x, body.y).to_dict()
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from None


@app.post("/api/drought")
def drought(body: DroughtIn) -> dict:
    return runner.world.drought(body.factor)


class ModelIn(BaseModel):
    name: str = Field(..., description='"ml" or "rule"')


@app.post("/api/model")
def set_model(body: ModelIn) -> dict:
    """Switch between the trained ML model and the hand-written rule, live."""
    try:
        key = runner.world.set_model(body.name)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return {"model": runner.world.model.name, "modelKey": key, "models": list(runner.world.models)}


@app.get("/api/water")
def water() -> dict:
    w = runner.world.water
    return {**w.summary(), "towns": [t.to_dict() for t in w.towns]}


@app.get("/api/ledger")
def ledger() -> dict:
    """All records, plus the anomaly detector's flags (index -> score, ratio, reason)."""
    w = runner.world
    return {
        "entries": w.ledger.to_list(),
        "flags": {str(i): f for i, f in w.flagged.items()},
        "published": [fp.to_dict() for fp in w.ledger.published],
    }


@app.get("/api/ledger/verify")
def verify() -> dict:
    return runner.world.ledger.verify().to_dict()


@app.post("/api/ledger/sabotage")
def sabotage(body: SabotageIn) -> dict:
    try:
        entry = runner.world.ledger.tamper(
            body.index, rehash=body.rehash, rewrite=body.rewrite, amount=round(body.amount, 2)
        )
    except IndexError as e:
        raise HTTPException(status_code=404, detail=str(e)) from None
    how = " and every hash after it recomputed" if body.rewrite else ""
    runner.world.emit("sabotage", f"Ledger entry #{body.index} was edited{how}", index=body.index)
    runner._audited_size = -1  # an edited amount can also look suspicious: re-audit next tick
    return entry.to_dict()


@app.post("/api/reset")
async def reset(body: ResetIn) -> dict:
    runner.world = World(seed=config.DEFAULT_SEED if body.seed is None else body.seed)
    runner._audited_size, runner._audited_tick = 0, -(10**9)
    await runner.broadcast({**runner.world.init_message(), "paused": runner.paused})
    return {"ok": True, "seed": runner.world.seed}


async def set_paused(paused: bool) -> dict:
    runner.paused = paused
    await runner.broadcast({"type": "status", "paused": paused})
    return {"paused": paused}


@app.post("/api/pause")
async def pause() -> dict:
    """Freeze the simulation (actions like dropping a thumper still work)."""
    return await set_paused(True)


@app.post("/api/resume")
async def resume() -> dict:
    return await set_paused(False)


@app.websocket("/ws")
async def ws(socket: WebSocket) -> None:
    await socket.accept()
    await socket.send_json({**runner.world.init_message(), "paused": runner.paused})
    runner.clients.add(socket)
    try:
        while True:
            await socket.receive_text()  # clients don't send anything; this detects disconnects
    except WebSocketDisconnect:
        pass
    finally:
        runner.clients.discard(socket)
