# AI Cricket Captain Simulator — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship a multiplayer "coaching simulator" web app where fans pick a bowler and field strategy each over of a live (or replayed) cricket match, get scored against the captain's actual move, and rank on a shared leaderboard. Deploy to GCP Cloud Run in under 2 hours.

**Architecture:** Two Cloud Run services (FastAPI + Next.js) sharing a single FastAPI instance (min=1, max=1) that holds in-memory state, polls Cricbuzz RapidAPI in the background, and uses Vertex AI Gemini for explanations.

**Tech Stack:** Python 3.11 / FastAPI / httpx / google-cloud-aiplatform · Next.js 14 (App Router) / TypeScript / Tailwind · GCP Cloud Run / Artifact Registry / Secret Manager / Vertex AI · Cricbuzz RapidAPI.

> **NOTE — testing approach:** Per design spec section 14, this hackathon plan uses **manual smoke tests only**, not TDD. Tasks below ship code in vertical slices and verify with curl + browser checks, not pytest.

---

## File Structure

```
hack2/
├── docs/superpowers/
│   ├── specs/2026-05-06-coaching-simulator-design.md
│   └── plans/2026-05-06-coaching-simulator.md
├── api/
│   ├── main.py            # FastAPI app, routes, lifespan, CORS
│   ├── settings.py        # env-var config (project, region, key, fallback id)
│   ├── cricbuzz.py        # async RapidAPI client + endpoint wrappers
│   ├── state.py           # MatchState, UserState, in-memory store, asyncio.Lock
│   ├── match_engine.py    # match selection, live poller, replay ticker
│   ├── scoring.py         # deterministic scoring rules + archetype detection
│   ├── llm.py             # Vertex AI Gemini client + template fallback
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .dockerignore
├── web/
│   ├── app/
│   │   ├── layout.tsx
│   │   ├── page.tsx       # single-page UI: dashboard + decision + leaderboard
│   │   └── globals.css
│   ├── lib/api.ts         # typed fetch helpers
│   ├── package.json
│   ├── tsconfig.json
│   ├── next.config.mjs
│   ├── tailwind.config.ts
│   ├── postcss.config.js
│   ├── Dockerfile
│   └── .dockerignore
└── deploy/
    └── deploy.ps1         # one-shot GCP setup + deploy
```

Each file's responsibility is intentionally narrow so large edits don't have to touch many files.

---

## Task 1: GCP project setup

**Files:** none yet (CLI only)

- [ ] **Step 1: Confirm gcloud is configured**

Run (PowerShell):
```powershell
gcloud config list
```
Expected: `account = manojkasula.mj@gmail.com`, `project = hack2-495514`. If not, run `gcloud config set project hack2-495514`.

- [ ] **Step 2: Enable all required APIs**

Run:
```powershell
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com aiplatform.googleapis.com iam.googleapis.com cloudresourcemanager.googleapis.com
```
Expected: `Operation … finished successfully` (may take 30–60 s).

- [ ] **Step 3: Create Artifact Registry repo**

Run:
```powershell
gcloud artifacts repositories create cricket --repository-format=docker --location=us-central1 --description="Cricket simulator images"
```
Expected: `Created repository [cricket]`. If already exists, ignore the `ALREADY_EXISTS` error.

- [ ] **Step 4: Create Secret for RapidAPI key**

Run:
```powershell
$key = "REPLACE_WITH_ROTATED_KEY"
$key | gcloud secrets create rapidapi-key --data-file=- --replication-policy=automatic
```
If secret already exists, instead run:
```powershell
$key | gcloud secrets versions add rapidapi-key --data-file=-
```
Expected: `Created secret [rapidapi-key]` or `Created version [N]`.

- [ ] **Step 5: Create runtime service account**

Run:
```powershell
gcloud iam service-accounts create cricket-runtime --display-name="Cricket simulator runtime"
```
Expected: `Created service account [cricket-runtime]`. Ignore `ALREADY_EXISTS`.

- [ ] **Step 6: Grant SA the two roles it needs**

Run:
```powershell
$sa = "cricket-runtime@hack2-495514.iam.gserviceaccount.com"
gcloud projects add-iam-policy-binding hack2-495514 --member="serviceAccount:$sa" --role="roles/aiplatform.user"
gcloud projects add-iam-policy-binding hack2-495514 --member="serviceAccount:$sa" --role="roles/secretmanager.secretAccessor"
```
Expected: two `Updated IAM policy` outputs.

- [ ] **Step 7: Configure Docker auth for AR**

Run:
```powershell
gcloud auth configure-docker us-central1-docker.pkg.dev --quiet
```
Expected: `Adding credentials for: us-central1-docker.pkg.dev`.

---

## Task 2: Python project scaffold

**Files:** `api/requirements.txt`, `api/settings.py`, `api/.dockerignore`

- [ ] **Step 1: Create `api/requirements.txt`**

```
fastapi==0.115.0
uvicorn[standard]==0.30.6
httpx==0.27.2
google-cloud-aiplatform==1.71.1
pydantic==2.9.2
```

- [ ] **Step 2: Create `api/settings.py`**

```python
import os

PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT", "hack2-495514")
VERTEX_LOCATION = os.getenv("VERTEX_LOCATION", "us-central1")
RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY", "")
RAPIDAPI_HOST = "cricbuzz-cricket.p.rapidapi.com"
RAPIDAPI_BASE = f"https://{RAPIDAPI_HOST}"
FALLBACK_MATCH_ID = int(os.getenv("FALLBACK_MATCH_ID", "41881"))
LIVE_POLL_INTERVAL_S = 5
REPLAY_TICK_INTERVAL_S = 30
LIVE_DISCOVERY_INTERVAL_S = 60
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*").split(",")
```

- [ ] **Step 3: Create `api/.dockerignore`**

```
__pycache__
*.pyc
.venv
.env
.pytest_cache
```

---

## Task 3: Cricbuzz client

**Files:** `api/cricbuzz.py`

- [ ] **Step 1: Create `api/cricbuzz.py`**

```python
import httpx
from typing import Any
from settings import RAPIDAPI_KEY, RAPIDAPI_HOST, RAPIDAPI_BASE

_HEADERS = {
    "x-rapidapi-key": RAPIDAPI_KEY,
    "x-rapidapi-host": RAPIDAPI_HOST,
    "Content-Type": "application/json",
}


class CricbuzzClient:
    def __init__(self) -> None:
        self._client = httpx.AsyncClient(
            base_url=RAPIDAPI_BASE, headers=_HEADERS, timeout=10.0
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def _get(self, path: str) -> dict[str, Any]:
        resp = await self._client.get(path)
        resp.raise_for_status()
        return resp.json()

    async def live_matches(self) -> dict[str, Any]:
        return await self._get("/matches/v1/live")

    async def match_info(self, match_id: int) -> dict[str, Any]:
        return await self._get(f"/mcenter/v1/{match_id}")

    async def scard(self, match_id: int) -> dict[str, Any]:
        return await self._get(f"/mcenter/v1/{match_id}/scard")

    async def hscard(self, match_id: int) -> dict[str, Any]:
        return await self._get(f"/mcenter/v1/{match_id}/hscard")

    async def overs(self, match_id: int) -> dict[str, Any]:
        return await self._get(f"/mcenter/v1/{match_id}/overs")

    async def commentary(self, match_id: int) -> dict[str, Any]:
        return await self._get(f"/mcenter/v1/{match_id}/comm")

    async def hcommentary(self, match_id: int) -> dict[str, Any]:
        return await self._get(f"/mcenter/v1/{match_id}/hcomm")

    async def team(self, match_id: int, team_id: int) -> dict[str, Any]:
        return await self._get(f"/mcenter/v1/{match_id}/team/{team_id}")
```

---

## Task 4: In-memory state store

**Files:** `api/state.py`

- [ ] **Step 1: Create `api/state.py`**

```python
from __future__ import annotations
import asyncio
from dataclasses import dataclass, field
from typing import Literal, Optional

Mode = Literal["LIVE", "REPLAY", "WAITING"]
Field = Literal["aggressive", "balanced", "defensive"]


@dataclass
class Bowler:
    id: str
    name: str
    archetype: Literal["pace", "spin"]


@dataclass
class OverResult:
    over: int
    bowler_id: str
    bowler_name: str
    runs: int
    wickets: int


@dataclass
class Decision:
    username: str
    over: int
    bowler_id: str
    field: Field
    submitted_at: float


@dataclass
class ScoredDecision:
    decision: Decision
    score: int
    breakdown: dict[str, int]
    explanation: str
    captain: OverResult


@dataclass
class UserState:
    username: str
    total_score: int = 0
    overs_answered: int = 0
    history: list[ScoredDecision] = field(default_factory=list)

    @property
    def tactical_iq(self) -> float:
        if self.overs_answered == 0:
            return 0.0
        return round(self.total_score / self.overs_answered, 1)


@dataclass
class MatchState:
    mode: Mode = "WAITING"
    match_id: Optional[int] = None
    series_name: str = ""
    team_a: str = ""
    team_b: str = ""
    score: str = ""
    current_over: int = 0
    current_innings: int = 1
    completed_overs: list[OverResult] = field(default_factory=list)
    available_bowlers: list[Bowler] = field(default_factory=list)
    pending_decisions: dict[tuple[str, int], Decision] = field(default_factory=dict)


class Store:
    def __init__(self) -> None:
        self.match = MatchState()
        self.users: dict[str, UserState] = {}
        self.lock = asyncio.Lock()

    def get_or_create_user(self, username: str) -> UserState:
        u = self.users.get(username)
        if u is None:
            u = UserState(username=username)
            self.users[username] = u
        return u

    def leaderboard(self, limit: int = 20) -> list[UserState]:
        return sorted(
            self.users.values(),
            key=lambda u: (u.total_score, u.overs_answered),
            reverse=True,
        )[:limit]


store = Store()
```

---

## Task 5: Scoring engine

**Files:** `api/scoring.py`

- [ ] **Step 1: Create `api/scoring.py`**

```python
from state import Bowler, Decision, OverResult


_KNOWN_SPINNER_KEYWORDS = (
    "spin", "chahal", "ashwin", "jadeja", "rashid", "kuldeep",
    "axar", "moeen", "maharaj", "shamsi", "noor", "santner",
)


def archetype_for(name: str, role: str = "") -> str:
    n = (name or "").lower()
    r = (role or "").lower()
    if "spin" in r:
        return "spin"
    if any(k in n for k in _KNOWN_SPINNER_KEYWORDS):
        return "spin"
    return "pace"


def score_decision(
    decision: Decision,
    actual: OverResult,
    fan_bowler: Bowler,
    actual_archetype: str,
) -> tuple[int, dict[str, int]]:
    breakdown: dict[str, int] = {}

    if decision.bowler_id == actual.bowler_id:
        breakdown["bowler_exact"] = 30
    elif fan_bowler.archetype == actual_archetype:
        breakdown["bowler_archetype"] = 10

    if actual.runs <= 6:
        breakdown["economical_over"] = 10
    if actual.wickets >= 1:
        breakdown["wicket_over"] = 20

    f = decision.field
    if actual.wickets >= 1 and f == "aggressive":
        breakdown["field_aggressive"] = 10
    elif 7 <= actual.runs <= 11 and f == "balanced":
        breakdown["field_balanced"] = 10
    elif actual.runs <= 6 and f == "defensive":
        breakdown["field_defensive"] = 10

    return sum(breakdown.values()), breakdown
```

---

## Task 6: LLM explanation

**Files:** `api/llm.py`

- [ ] **Step 1: Create `api/llm.py`**

```python
import asyncio
from settings import PROJECT_ID, VERTEX_LOCATION

try:
    import vertexai
    from vertexai.generative_models import GenerativeModel
    vertexai.init(project=PROJECT_ID, location=VERTEX_LOCATION)
    _model = GenerativeModel("gemini-2.5-flash")
    _ENABLED = True
except Exception as e:
    print(f"[llm] Vertex AI init failed, using template fallback: {e}")
    _ENABLED = False


def _template(ctx: dict) -> str:
    if ctx["score"] >= 50:
        return (
            f"Strong call. {ctx['fan_bowler']} matched the moment — "
            f"{ctx['runs']} runs and {ctx['wickets']} wicket(s) that over."
        )
    if ctx["score"] >= 20:
        return (
            f"Decent read on the over. Captain went with {ctx['actual_bowler']}, "
            f"giving {ctx['runs']} runs and {ctx['wickets']} wicket(s)."
        )
    return (
        f"Tough over to call. {ctx['actual_bowler']} ended up with "
        f"{ctx['runs']} runs and {ctx['wickets']} wicket(s)."
    )


async def explain(ctx: dict) -> str:
    if not _ENABLED:
        return _template(ctx)
    prompt = (
        "You are a cricket tactical analyst. In 2 short sentences, tell the fan "
        "if their pick was good or bad and why.\n\n"
        f"Match: {ctx['team_a']} vs {ctx['team_b']}, over {ctx['over']}, "
        f"score {ctx['score_str']}.\n"
        f"Fan picked: {ctx['fan_bowler']} ({ctx['fan_archetype']}) "
        f"with {ctx['fan_field']} field.\n"
        f"Captain bowled: {ctx['actual_bowler']} ({ctx['actual_archetype']}).\n"
        f"That over conceded {ctx['runs']} runs, {ctx['wickets']} wicket(s).\n"
        f"Fan's tactical score: {ctx['score']}/70."
    )
    try:
        resp = await asyncio.wait_for(
            asyncio.to_thread(_model.generate_content, prompt),
            timeout=3.0,
        )
        text = (resp.text or "").strip()
        return text or _template(ctx)
    except Exception as e:
        print(f"[llm] generate failed, falling back: {e}")
        return _template(ctx)
```

---

## Task 7: Match engine — selection + live poller + replay ticker

**Files:** `api/match_engine.py`

- [ ] **Step 1: Create `api/match_engine.py`**

```python
import asyncio
from typing import Any
from cricbuzz import CricbuzzClient
from settings import (
    FALLBACK_MATCH_ID, LIVE_POLL_INTERVAL_S,
    REPLAY_TICK_INTERVAL_S, LIVE_DISCOVERY_INTERVAL_S,
)
from state import (
    Bowler, OverResult, MatchState, ScoredDecision, store,
)
from scoring import archetype_for, score_decision
from llm import explain


def _safe_int(x: Any, default: int = 0) -> int:
    try:
        return int(float(x))
    except Exception:
        return default


def _pick_match(payload: dict) -> dict | None:
    """payload from /matches/v1/live → return one match dict or None."""
    candidates: list[tuple[int, dict]] = []  # (priority, raw)
    type_matches = (payload or {}).get("typeMatches", [])
    for tm in type_matches:
        series_matches = tm.get("seriesMatches", [])
        for sm in series_matches:
            sa = sm.get("seriesAdWrapper") or {}
            series_name = sa.get("seriesName", "")
            for m in sa.get("matches", []):
                info = m.get("matchInfo", {})
                state_str = (info.get("state") or "").lower()
                if "in progress" not in state_str and "live" not in state_str:
                    continue
                if "ipl" in series_name.lower() or "indian premier" in series_name.lower():
                    p = 1
                elif (info.get("matchFormat") or "") == "T20":
                    p = 2
                else:
                    p = 3
                candidates.append((p, {"info": info, "series_name": series_name}))
    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0])
    return candidates[0][1]


def _bowlers_from_team(team_payload: dict) -> list[Bowler]:
    out: list[Bowler] = []
    players = (team_payload or {}).get("players", {})
    for group in players.values() if isinstance(players, dict) else []:
        if not isinstance(group, list):
            continue
        for p in group:
            role = (p.get("role") or "").lower()
            if "bowl" not in role and "all" not in role:
                continue
            pid = str(p.get("id") or p.get("faceImageId") or p.get("name"))
            name = p.get("name") or p.get("fullName") or "Unknown"
            out.append(Bowler(id=pid, name=name, archetype=archetype_for(name, role)))
    # dedupe by id, cap to 6
    seen: set[str] = set()
    uniq: list[Bowler] = []
    for b in out:
        if b.id in seen:
            continue
        seen.add(b.id)
        uniq.append(b)
    return uniq[:6]


def _overs_from_payload(overs_payload: dict) -> list[OverResult]:
    """Cricbuzz /overs returns oversummary list."""
    out: list[OverResult] = []
    summaries = (overs_payload or {}).get("overSummaryList", []) or \
                (overs_payload or {}).get("overSummary", [])
    if not isinstance(summaries, list):
        return out
    for s in summaries:
        over_no = _safe_int(s.get("overNum") or s.get("oNum"))
        bowler_id = str(s.get("bowlerId") or s.get("bowler", {}).get("id") or "")
        bowler_name = s.get("bowlerName") or (s.get("bowler") or {}).get("name") or ""
        runs = _safe_int(s.get("runs") or s.get("rs"))
        wkts = _safe_int(s.get("wickets") or s.get("wkts"))
        if over_no <= 0:
            continue
        out.append(OverResult(
            over=over_no, bowler_id=bowler_id or bowler_name,
            bowler_name=bowler_name, runs=runs, wickets=wkts,
        ))
    out.sort(key=lambda o: o.over)
    return out


async def _settle_decisions(new_completed: list[OverResult]) -> None:
    """For each newly completed over, score every pending decision for that over."""
    async with store.lock:
        m = store.match
        merged: dict[int, OverResult] = {o.over: o for o in m.completed_overs}
        for o in new_completed:
            merged[o.over] = o
        m.completed_overs = sorted(merged.values(), key=lambda o: o.over)
        # current_over = next over to ask about = last completed + 1
        if m.completed_overs:
            m.current_over = m.completed_overs[-1].over + 1

        # bowler lookup for archetype
        bowler_by_id = {b.id: b for b in m.available_bowlers}
        for over_result in new_completed:
            actual_arch = archetype_for(over_result.bowler_name)
            keys = [k for k in m.pending_decisions if k[1] == over_result.over]
            for key in keys:
                d = m.pending_decisions.pop(key)
                fan_bowler = bowler_by_id.get(d.bowler_id) or Bowler(
                    id=d.bowler_id, name=d.bowler_id, archetype="pace",
                )
                score, breakdown = score_decision(d, over_result, fan_bowler, actual_arch)
                ctx = {
                    "team_a": m.team_a, "team_b": m.team_b,
                    "over": over_result.over, "score_str": m.score,
                    "fan_bowler": fan_bowler.name, "fan_archetype": fan_bowler.archetype,
                    "fan_field": d.field,
                    "actual_bowler": over_result.bowler_name,
                    "actual_archetype": actual_arch,
                    "runs": over_result.runs, "wickets": over_result.wickets,
                    "score": score,
                }
                explanation = await explain(ctx)
                user = store.get_or_create_user(d.username)
                user.total_score += score
                user.overs_answered += 1
                user.history.append(ScoredDecision(
                    decision=d, score=score, breakdown=breakdown,
                    explanation=explanation, captain=over_result,
                ))


async def live_loop(client: CricbuzzClient) -> None:
    """Pick a match, then poll it. Fall back to REPLAY if none."""
    while True:
        try:
            picked = await client.live_matches()
            chosen = _pick_match(picked)
            if not chosen:
                await replay_loop(client)
                return
            info = chosen["info"]
            mid = int(info["matchId"])
            store.match.mode = "LIVE"
            store.match.match_id = mid
            store.match.series_name = chosen["series_name"]
            store.match.team_a = (info.get("team1") or {}).get("teamName", "Team A")
            store.match.team_b = (info.get("team2") or {}).get("teamName", "Team B")
            await _refresh_squad(client, mid, info)
            while True:
                try:
                    overs_payload = await client.overs(mid)
                    completed = _overs_from_payload(overs_payload)
                    have = {o.over for o in store.match.completed_overs}
                    new_ones = [o for o in completed if o.over not in have]
                    if new_ones:
                        await _settle_decisions(new_ones)
                    try:
                        scard = await client.scard(mid)
                        store.match.score = _format_score(scard)
                    except Exception:
                        pass
                except Exception as e:
                    print(f"[live_loop] poll error: {e}")
                await asyncio.sleep(LIVE_POLL_INTERVAL_S)
        except Exception as e:
            print(f"[live_loop] outer error: {e}")
            await asyncio.sleep(LIVE_DISCOVERY_INTERVAL_S)


def _format_score(scard: dict) -> str:
    try:
        innings = (scard or {}).get("scoreCard", []) or (scard or {}).get("innings", [])
        if not innings:
            return ""
        last = innings[-1]
        bs = last.get("batTeamDetails") or last.get("batsmanDetails") or {}
        runs = bs.get("runs") or bs.get("score") or last.get("score") or 0
        wkts = bs.get("wickets") or last.get("wickets") or 0
        overs = bs.get("overs") or last.get("overs") or 0
        return f"{runs}/{wkts} ({overs} ov)"
    except Exception:
        return ""


async def _refresh_squad(client: CricbuzzClient, mid: int, info: dict) -> None:
    bowling_team_id = None
    for k in ("team1", "team2"):
        t = info.get(k) or {}
        if t.get("isBowling") or t.get("bowling"):
            bowling_team_id = t.get("teamId") or t.get("id")
    if not bowling_team_id:
        bowling_team_id = (info.get("team2") or {}).get("teamId")
    if not bowling_team_id:
        return
    try:
        team_payload = await client.team(mid, int(bowling_team_id))
        store.match.available_bowlers = _bowlers_from_team(team_payload)
    except Exception as e:
        print(f"[squad] refresh failed: {e}")


async def replay_loop(client: CricbuzzClient) -> None:
    mid = FALLBACK_MATCH_ID
    store.match.mode = "REPLAY"
    store.match.match_id = mid
    store.match.series_name = "Sample Match (replay)"
    try:
        info = await client.match_info(mid)
        mi = info.get("matchInfo") or info
        store.match.team_a = (mi.get("team1") or {}).get("teamName", "Team A")
        store.match.team_b = (mi.get("team2") or {}).get("teamName", "Team B")
    except Exception:
        pass
    try:
        overs_payload = await client.overs(mid)
        full = _overs_from_payload(overs_payload)
    except Exception as e:
        print(f"[replay] failed to load overs: {e}")
        full = []
    # naive squad: distinct bowlers from overs payload
    seen: dict[str, Bowler] = {}
    for o in full:
        if o.bowler_id and o.bowler_id not in seen:
            seen[o.bowler_id] = Bowler(
                id=o.bowler_id, name=o.bowler_name or o.bowler_id,
                archetype=archetype_for(o.bowler_name or ""),
            )
    store.match.available_bowlers = list(seen.values())[:6]

    revealed: list[OverResult] = []
    for o in full:
        revealed.append(o)
        await _settle_decisions([o])
        store.match.score = f"after over {o.over}"
        await asyncio.sleep(REPLAY_TICK_INTERVAL_S)
```

---

## Task 8: FastAPI app + routes

**Files:** `api/main.py`

- [ ] **Step 1: Create `api/main.py`**

```python
import asyncio
from contextlib import asynccontextmanager
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import time

from settings import ALLOWED_ORIGINS
from cricbuzz import CricbuzzClient
from match_engine import live_loop
from state import Decision, store


_client: CricbuzzClient | None = None
_bg_task: asyncio.Task | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _client, _bg_task
    _client = CricbuzzClient()
    _bg_task = asyncio.create_task(live_loop(_client))
    try:
        yield
    finally:
        if _bg_task:
            _bg_task.cancel()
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
```

- [ ] **Step 2: Smoke-run locally (optional, takes ~30 s)**

```powershell
$env:RAPIDAPI_KEY="<key>"
$env:GOOGLE_CLOUD_PROJECT="hack2-495514"
cd "C:\Users\Manoj Kasula\Desktop\hack2\api"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --port 8080
```
Expected: `Uvicorn running on http://0.0.0.0:8080`. Hit `http://localhost:8080/health` in browser, see `{"ok":true,"mode":"WAITING"}` initially, then `LIVE` or `REPLAY`. Skip if pressed for time and trust Cloud Run.

---

## Task 9: API Dockerfile

**Files:** `api/Dockerfile`

- [ ] **Step 1: Create `api/Dockerfile`**

```dockerfile
FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PORT=8080
CMD ["sh","-c","uvicorn main:app --host 0.0.0.0 --port ${PORT}"]
```

---

## Task 10: Next.js scaffold

**Files:** `web/package.json`, `web/tsconfig.json`, `web/next.config.mjs`, `web/tailwind.config.ts`, `web/postcss.config.js`, `web/.dockerignore`

- [ ] **Step 1: Create `web/package.json`**

```json
{
  "name": "cricket-web",
  "version": "0.1.0",
  "private": true,
  "scripts": {
    "dev": "next dev -p 3000",
    "build": "next build",
    "start": "next start -p ${PORT:-3000}"
  },
  "dependencies": {
    "next": "14.2.13",
    "react": "18.3.1",
    "react-dom": "18.3.1"
  },
  "devDependencies": {
    "@types/node": "20.16.10",
    "@types/react": "18.3.11",
    "@types/react-dom": "18.3.0",
    "autoprefixer": "10.4.20",
    "postcss": "8.4.47",
    "tailwindcss": "3.4.13",
    "typescript": "5.6.2"
  }
}
```

- [ ] **Step 2: Create `web/tsconfig.json`**

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["dom","dom.iterable","esnext"],
    "allowJs": false,
    "skipLibCheck": true,
    "strict": true,
    "noEmit": true,
    "esModuleInterop": true,
    "module": "esnext",
    "moduleResolution": "bundler",
    "resolveJsonModule": true,
    "isolatedModules": true,
    "jsx": "preserve",
    "incremental": true,
    "plugins": [{ "name": "next" }],
    "paths": { "@/*": ["./*"] }
  },
  "include": ["next-env.d.ts","**/*.ts","**/*.tsx",".next/types/**/*.ts"],
  "exclude": ["node_modules"]
}
```

- [ ] **Step 3: Create `web/next.config.mjs`**

```js
/** @type {import('next').NextConfig} */
const nextConfig = {
  output: 'standalone',
  reactStrictMode: true,
};
export default nextConfig;
```

- [ ] **Step 4: Create `web/tailwind.config.ts`**

```ts
import type { Config } from "tailwindcss";
const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: { extend: {} },
  plugins: [],
};
export default config;
```

- [ ] **Step 5: Create `web/postcss.config.js`**

```js
module.exports = { plugins: { tailwindcss: {}, autoprefixer: {} } };
```

- [ ] **Step 6: Create `web/.dockerignore`**

```
node_modules
.next
.env
```

---

## Task 11: Next.js app shell + API client

**Files:** `web/app/layout.tsx`, `web/app/globals.css`, `web/lib/api.ts`

- [ ] **Step 1: Create `web/app/globals.css`**

```css
@tailwind base;
@tailwind components;
@tailwind utilities;

body { @apply bg-slate-950 text-slate-100; }
```

- [ ] **Step 2: Create `web/app/layout.tsx`**

```tsx
import "./globals.css";
import type { ReactNode } from "react";

export const metadata = {
  title: "AI Cricket Captain Simulator",
  description: "Make tactical decisions live and rank against fellow fans",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen">{children}</body>
    </html>
  );
}
```

- [ ] **Step 3: Create `web/lib/api.ts`**

```ts
const BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8080";

export type Bowler = { id: string; name: string; archetype: "pace" | "spin" };
export type LastResult = {
  over: number;
  fan_bowler: string;
  fan_field: string;
  actual_bowler: string;
  actual_runs: number;
  actual_wickets: number;
  score: number;
  breakdown: Record<string, number>;
  explanation: string;
} | null;

export type StateResp = {
  mode: "LIVE" | "REPLAY" | "WAITING";
  match_id: number | null;
  series_name: string;
  team_a: string;
  team_b: string;
  score: string;
  current_over: number;
  available_bowlers: Bowler[];
  decision_open: boolean;
  last_result: LastResult;
};

export type LeaderRow = {
  username: string;
  tactical_iq: number;
  total_score: number;
  overs_answered: number;
};

export async function getState(username?: string): Promise<StateResp> {
  const u = username ? `?username=${encodeURIComponent(username)}` : "";
  const r = await fetch(`${BASE}/state${u}`, { cache: "no-store" });
  if (!r.ok) throw new Error("state failed");
  return r.json();
}

export async function getLeaderboard(): Promise<{ users: LeaderRow[] }> {
  const r = await fetch(`${BASE}/leaderboard`, { cache: "no-store" });
  if (!r.ok) throw new Error("leaderboard failed");
  return r.json();
}

export async function decide(body: {
  username: string; over: number; bowler_id: string; field: string;
}): Promise<{ accepted: true }> {
  const r = await fetch(`${BASE}/decide`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) {
    const t = await r.text();
    throw new Error(`decide failed: ${r.status} ${t}`);
  }
  return r.json();
}
```

---

## Task 12: Next.js page UI

**Files:** `web/app/page.tsx`

- [ ] **Step 1: Create `web/app/page.tsx`**

```tsx
"use client";

import { useEffect, useMemo, useState } from "react";
import { decide, getLeaderboard, getState, LeaderRow, StateResp } from "../lib/api";

const FIELDS = ["aggressive", "balanced", "defensive"] as const;

export default function Page() {
  const [username, setUsername] = useState<string>("");
  const [usernameInput, setUsernameInput] = useState<string>("");
  const [state, setState] = useState<StateResp | null>(null);
  const [leader, setLeader] = useState<LeaderRow[]>([]);
  const [bowlerId, setBowlerId] = useState<string>("");
  const [fieldChoice, setFieldChoice] = useState<typeof FIELDS[number]>("balanced");
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState<number | null>(null);
  const [err, setErr] = useState<string>("");

  useEffect(() => {
    const u = typeof window !== "undefined" ? localStorage.getItem("username") : null;
    if (u) setUsername(u);
  }, []);

  useEffect(() => {
    if (!username) return;
    let alive = true;
    const tick = async () => {
      try {
        const [s, l] = await Promise.all([getState(username), getLeaderboard()]);
        if (!alive) return;
        setState(s);
        setLeader(l.users);
        if (s.current_over !== submitted) {
          // new over question — clear submitted lock
        }
      } catch (e: any) {
        setErr(e?.message ?? "fetch failed");
      }
    };
    tick();
    const id = setInterval(tick, 3000);
    return () => { alive = false; clearInterval(id); };
  }, [username, submitted]);

  const canSubmit = useMemo(
    () => !!username && !!state && state.decision_open && !!bowlerId && submitting === false,
    [username, state, bowlerId, submitting]
  );

  async function onSetUsername() {
    const u = usernameInput.trim();
    if (!u) return;
    localStorage.setItem("username", u);
    setUsername(u);
  }

  async function onSubmit() {
    if (!state || !username) return;
    setSubmitting(true);
    setErr("");
    try {
      await decide({
        username, over: state.current_over,
        bowler_id: bowlerId, field: fieldChoice,
      });
      setSubmitted(state.current_over);
      setBowlerId("");
    } catch (e: any) {
      setErr(e?.message ?? "submit failed");
    } finally {
      setSubmitting(false);
    }
  }

  if (!username) {
    return (
      <main className="max-w-md mx-auto p-8">
        <h1 className="text-3xl font-bold mb-6">AI Cricket Captain Simulator</h1>
        <p className="mb-4 text-slate-300">
          Pick a username to start playing.
        </p>
        <div className="flex gap-2">
          <input
            value={usernameInput}
            onChange={(e) => setUsernameInput(e.target.value)}
            placeholder="Username"
            className="flex-1 rounded bg-slate-800 px-3 py-2 outline-none"
            maxLength={24}
          />
          <button
            onClick={onSetUsername}
            className="rounded bg-emerald-600 px-4 py-2 font-semibold hover:bg-emerald-500"
          >
            Enter
          </button>
        </div>
      </main>
    );
  }

  return (
    <main className="max-w-5xl mx-auto p-6 space-y-6">
      <header className="flex items-center justify-between">
        <h1 className="text-2xl md:text-3xl font-bold">AI Cricket Captain Simulator</h1>
        <div className="text-sm text-slate-400">
          Playing as <span className="text-emerald-400 font-semibold">{username}</span>
        </div>
      </header>

      <div className="grid md:grid-cols-3 gap-6">
        <section className="md:col-span-2 rounded-lg bg-slate-900 p-5 space-y-3">
          <div className="flex items-center justify-between">
            <div className="text-xs uppercase tracking-widest text-slate-400">
              {state?.mode ?? "…"} · {state?.series_name || "—"}
            </div>
            <div className="text-xs text-slate-500">match #{state?.match_id ?? "—"}</div>
          </div>
          <div className="text-2xl font-bold">
            {state?.team_a} <span className="text-slate-500">vs</span> {state?.team_b}
          </div>
          <div className="text-lg text-emerald-300">{state?.score || "waiting…"}</div>
          <div className="text-sm text-slate-400">Current decision over: <b>{state?.current_over ?? "—"}</b></div>

          <div className="border-t border-slate-800 pt-4 mt-2">
            <h2 className="font-semibold mb-3">Who bowls over {state?.current_over ?? "?"}?</h2>
            {state && state.available_bowlers.length === 0 && (
              <div className="text-slate-500 text-sm">Loading squad…</div>
            )}
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
              {state?.available_bowlers.map((b) => (
                <button
                  key={b.id}
                  onClick={() => setBowlerId(b.id)}
                  className={`rounded px-3 py-2 text-left text-sm border ${
                    bowlerId === b.id
                      ? "border-emerald-500 bg-emerald-900/30"
                      : "border-slate-800 bg-slate-800 hover:bg-slate-700"
                  }`}
                >
                  <div className="font-semibold">{b.name}</div>
                  <div className="text-xs text-slate-400">{b.archetype}</div>
                </button>
              ))}
            </div>

            <h3 className="font-semibold mt-4 mb-2">Field strategy</h3>
            <div className="flex gap-2">
              {FIELDS.map((f) => (
                <button
                  key={f}
                  onClick={() => setFieldChoice(f)}
                  className={`rounded px-3 py-1.5 text-sm capitalize border ${
                    fieldChoice === f
                      ? "border-emerald-500 bg-emerald-900/30"
                      : "border-slate-800 bg-slate-800 hover:bg-slate-700"
                  }`}
                >
                  {f}
                </button>
              ))}
            </div>

            <button
              disabled={!canSubmit}
              onClick={onSubmit}
              className="mt-4 rounded bg-emerald-600 disabled:bg-slate-700 disabled:text-slate-500 px-5 py-2 font-semibold hover:bg-emerald-500"
            >
              {submitting ? "Submitting…" : state?.decision_open ? "Submit decision" : "Waiting for next over…"}
            </button>
            {err && <div className="text-red-400 text-sm mt-2">{err}</div>}
          </div>

          {state?.last_result && (
            <div className="border-t border-slate-800 pt-4 mt-2 space-y-1">
              <div className="text-xs uppercase tracking-widest text-slate-400">Last over result</div>
              <div className="text-sm">
                You picked <b>{state.last_result.fan_bowler}</b> ({state.last_result.fan_field}).
                Captain bowled <b>{state.last_result.actual_bowler}</b> →{" "}
                {state.last_result.actual_runs} runs, {state.last_result.actual_wickets} wkt.
              </div>
              <div className="text-emerald-300 font-bold text-lg">
                Score: {state.last_result.score} / 70
              </div>
              <div className="text-slate-300 text-sm italic">
                “{state.last_result.explanation}”
              </div>
            </div>
          )}
        </section>

        <aside className="rounded-lg bg-slate-900 p-5">
          <h2 className="font-bold mb-3">Leaderboard</h2>
          {leader.length === 0 && <div className="text-slate-500 text-sm">No players yet.</div>}
          <ol className="space-y-1.5">
            {leader.map((u, i) => (
              <li
                key={u.username}
                className={`flex justify-between text-sm ${
                  u.username === username ? "text-emerald-300 font-semibold" : ""
                }`}
              >
                <span>
                  {i + 1}. {u.username}
                </span>
                <span>
                  {u.total_score} <span className="text-slate-500">({u.tactical_iq} IQ)</span>
                </span>
              </li>
            ))}
          </ol>
        </aside>
      </div>
    </main>
  );
}
```

---

## Task 13: Web Dockerfile

**Files:** `web/Dockerfile`

- [ ] **Step 1: Create `web/Dockerfile`**

```dockerfile
FROM node:20-alpine AS deps
WORKDIR /app
COPY package.json ./
RUN npm install --no-audit --no-fund

FROM node:20-alpine AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
ARG NEXT_PUBLIC_API_URL
ENV NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL}
RUN npm run build

FROM node:20-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production PORT=3000
COPY --from=builder /app/public ./public
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
EXPOSE 3000
CMD ["node","server.js"]
```

(`output: "standalone"` in `next.config.mjs` produces `.next/standalone`.)

---

## Task 14: Build + deploy script

**Files:** `deploy/deploy.ps1`

- [ ] **Step 1: Create `deploy/deploy.ps1`**

```powershell
param(
  [string]$Project = "hack2-495514",
  [string]$Region  = "us-central1",
  [string]$Repo    = "cricket"
)

$ErrorActionPreference = "Stop"

$Image = "$Region-docker.pkg.dev/$Project/$Repo"
$ApiTag = "$Image/api:v1"
$WebTag = "$Image/web:v1"
$Sa     = "cricket-runtime@$Project.iam.gserviceaccount.com"

Write-Host "==> Building API image"
gcloud builds submit ./api --tag $ApiTag --project $Project --quiet

Write-Host "==> Deploying cricket-api"
gcloud run deploy cricket-api `
  --image $ApiTag `
  --region $Region `
  --service-account $Sa `
  --update-secrets "RAPIDAPI_KEY=rapidapi-key:latest" `
  --set-env-vars "GOOGLE_CLOUD_PROJECT=$Project,VERTEX_LOCATION=$Region,FALLBACK_MATCH_ID=41881" `
  --min-instances 1 --max-instances 1 `
  --cpu 1 --memory 512Mi `
  --port 8080 `
  --allow-unauthenticated `
  --project $Project --quiet

$ApiUrl = (gcloud run services describe cricket-api --region $Region --project $Project --format "value(status.url)").Trim()
Write-Host "API URL: $ApiUrl"

Write-Host "==> Building Web image (NEXT_PUBLIC_API_URL=$ApiUrl)"
gcloud builds submit ./web --tag $WebTag --project $Project --quiet `
  --substitutions "_API_URL=$ApiUrl" `
  --config (Join-Path $PSScriptRoot "web-cloudbuild.yaml") 2>$null

# fallback if no cloudbuild yaml: do a docker build locally
if ($LASTEXITCODE -ne 0) {
  docker build --build-arg "NEXT_PUBLIC_API_URL=$ApiUrl" -t $WebTag ./web
  docker push $WebTag
}

Write-Host "==> Deploying cricket-web"
gcloud run deploy cricket-web `
  --image $WebTag `
  --region $Region `
  --port 3000 `
  --cpu 1 --memory 512Mi `
  --max-instances 3 `
  --allow-unauthenticated `
  --project $Project --quiet

$WebUrl = (gcloud run services describe cricket-web --region $Region --project $Project --format "value(status.url)").Trim()
Write-Host ""
Write-Host "==================================================="
Write-Host "  API: $ApiUrl"
Write-Host "  WEB: $WebUrl"
Write-Host "==================================================="
```

- [ ] **Step 2: Create `deploy/web-cloudbuild.yaml`**

```yaml
steps:
  - name: gcr.io/cloud-builders/docker
    args:
      - build
      - --build-arg
      - "NEXT_PUBLIC_API_URL=${_API_URL}"
      - -t
      - "${_IMAGE}"
      - .
images:
  - "${_IMAGE}"
substitutions:
  _IMAGE: us-central1-docker.pkg.dev/hack2-495514/cricket/web:v1
  _API_URL: ""
options:
  logging: CLOUD_LOGGING_ONLY
```

(Using a config file is cleaner than `--substitutions` alone for build-args. If still flaky, fall back to local `docker build` — Step 1 handles both.)

---

## Task 15: Deploy + smoke test

**Files:** none

- [ ] **Step 1: Run deploy script**

```powershell
cd "C:\Users\Manoj Kasula\Desktop\hack2"
.\deploy\deploy.ps1
```
Expected: ends with `API: …` and `WEB: …` URLs.

- [ ] **Step 2: Hit `/health` on the API**

```powershell
curl <API_URL>/health
```
Expected: `{"ok":true,"mode":"WAITING"}` initially → within 60 s switches to `LIVE` or `REPLAY`.

- [ ] **Step 3: Hit `/state` on the API**

```powershell
curl "<API_URL>/state"
```
Expected: JSON with `mode`, `team_a`, `team_b`, `available_bowlers` (non-empty after match picked), `current_over` ≥ 1.

- [ ] **Step 4: Open WEB in two browser tabs**

- Tab A: enter username `coach1`
- Tab B: enter username `coach2`
- Both should see same teams, same current over, same leaderboard.

- [ ] **Step 5: Submit different decisions in both tabs**

- Tab A picks bowler 1 + Aggressive.
- Tab B picks bowler 2 + Defensive.
- Within ≤ 30 s (replay) or 1 over of live play, both tabs should show:
  - last_result with their respective fan_bowler
  - different scores
  - same captain truth
  - leaderboard updated, both names visible

- [ ] **Step 6: Ship — paste WEB URL to user**

---

## Task 16: Done — final checks

- [ ] **Step 1: Confirm Cloud Run instances**

```powershell
gcloud run services list --region us-central1
```
Expected: `cricket-api` and `cricket-web` both `Status: serving`.

- [ ] **Step 2: Confirm secret + IAM**

```powershell
gcloud secrets list
gcloud projects get-iam-policy hack2-495514 --flatten="bindings[].members" --filter="bindings.members:cricket-runtime*"
```
Expected: `rapidapi-key` listed; SA has `roles/aiplatform.user` and `roles/secretmanager.secretAccessor`.

- [ ] **Step 3: Capture demo URL for pitch**

Save the WEB URL somewhere obvious. Done.

---

**End of plan.**
