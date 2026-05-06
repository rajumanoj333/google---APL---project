import asyncio
import time
from contextlib import asynccontextmanager
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from settings import ALLOWED_ORIGINS
from cricbuzz import CricbuzzClient
from match_engine import live_loop
from live_ticker import live_ticker_loop
from state import Decision, store


_client: CricbuzzClient | None = None
_bg_task: asyncio.Task | None = None
_ticker_task: asyncio.Task | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _client, _bg_task, _ticker_task
    _client = CricbuzzClient()
    _bg_task = asyncio.create_task(live_loop(_client))
    _ticker_task = asyncio.create_task(live_ticker_loop())
    try:
        yield
    finally:
        for t in (_bg_task, _ticker_task):
            if t:
                t.cancel()
        if _client:
            await _client.close()


app = FastAPI(title="Cricket Captain Simulator", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["*"],
    allow_headers=["*"], allow_credentials=False,
)


class DecideBody(BaseModel):
    username: str = Field(min_length=1, max_length=24)
    over: int = Field(ge=1, le=200)
    bowler_id: str
    field: str  # aggressive | balanced | defensive


@app.get("/health")
async def health():
    return {"ok": True, "mode": store.match.mode}


@app.get("/state")
async def get_state(username: Optional[str] = None):
    m = store.match
    last_result = None
    if username and username in store.users:
        u = store.users[username]
        if u.history:
            sd = u.history[-1]
            last_result = {
                "over": sd.captain.over,
                "fan_bowler": next(
                    (b.name for b in m.available_bowlers
                     if b.id == sd.decision.bowler_id), sd.decision.bowler_id),
                "fan_field": sd.decision.field,
                "actual_bowler": sd.captain.bowler_name,
                "actual_runs": sd.captain.runs,
                "actual_wickets": sd.captain.wickets,
                "score": sd.score,
                "breakdown": sd.breakdown,
                "explanation": sd.explanation,
            }
    pending_for_user = False
    if username:
        for (u_, o_) in m.pending_decisions:
            if u_ == username and o_ == m.current_over:
                pending_for_user = True
                break
    return {
        "mode": m.mode,
        "match_id": m.match_id,
        "series_name": m.series_name,
        "team_a": m.team_a,
        "team_b": m.team_b,
        "score": m.score,
        "current_over": m.current_over,
        "available_bowlers": [
            {"id": b.id, "name": b.name, "archetype": b.archetype}
            for b in m.available_bowlers
        ],
        "decision_open": m.current_over > 0
            and bool(m.available_bowlers)
            and not pending_for_user,
        "last_result": last_result,
        "live_ticker": store.live_ticker,
    }


@app.post("/decide")
async def decide(body: DecideBody):
    if body.field not in ("aggressive", "balanced", "defensive"):
        raise HTTPException(400, "invalid field")
    m = store.match
    if body.over != m.current_over:
        raise HTTPException(409, "decision is for a different over than the current one")
    if not any(b.id == body.bowler_id for b in m.available_bowlers):
        raise HTTPException(400, "unknown bowler_id")
    key = (body.username, body.over)
    async with store.lock:
        if key in m.pending_decisions:
            raise HTTPException(409, "already submitted for this over")
        m.pending_decisions[key] = Decision(
            username=body.username, over=body.over, bowler_id=body.bowler_id,
            field=body.field, submitted_at=time.time(),
        )
        store.get_or_create_user(body.username)
    return {"accepted": True}


@app.get("/leaderboard")
async def leaderboard():
    return {
        "users": [
            {"username": u.username, "tactical_iq": u.tactical_iq,
             "total_score": u.total_score, "overs_answered": u.overs_answered}
            for u in store.leaderboard()
        ]
    }


@app.get("/me")
async def me(username: str):
    if username not in store.users:
        return {"username": username, "tactical_iq": 0.0, "history": []}
    u = store.users[username]
    return {
        "username": u.username,
        "tactical_iq": u.tactical_iq,
        "total_score": u.total_score,
        "overs_answered": u.overs_answered,
        "history": [
            {
                "over": sd.captain.over,
                "score": sd.score,
                "breakdown": sd.breakdown,
                "explanation": sd.explanation,
                "actual_bowler": sd.captain.bowler_name,
                "actual_runs": sd.captain.runs,
                "actual_wickets": sd.captain.wickets,
            }
            for sd in u.history
        ],
    }
