# AI Cricket Captain Simulator — Hackathon MVP Design (v2 — multiplayer)

**Date:** 2026-05-06
**Time budget:** 2 hours
**Project:** GCP `hack2-495514` (number 181195008442)

---

## 1. Goal

Multiplayer web app. Many fans watch the **same** live cricket match. Every over, each fan picks a bowler + field strategy. App scores each fan against what the captain actually did. Live shared leaderboard ranks everyone in real time.

The "ranking" only works because it is multiplayer — fans compete against each other.

## 2. Hard cuts (out of scope)

- Authentication
- Payments / real rewards
- Persistent database (Firestore, Postgres, anything)
- DRS decisions
- Win probability
- WebSockets (use HTTP polling)
- Multiple concurrent matches (one match at a time, server picks)
- Animations, video, audio, fancy UI
- Tests

## 3. Architecture

```
                 multiple fan browsers
                  |    |    |    |
                  v    v    v    v
            [ Next.js (Cloud Run, public) ]
                       |
                       | HTTPS, polling 3s
                       v
            [ FastAPI (Cloud Run, public, min=1 max=1) ]
                |               |               |
                v               v               v
         Cricbuzz RapidAPI   Vertex Gemini    in-memory dict
         (match data)       (explanations)   (users, scores)
```

**Why min=1 max=1 on the API:** in-memory state is lost on scale-out. Single instance keeps every fan's score consistent. Hackathon scale (≤100 concurrent fans) easily handled by one instance.

## 4. Data source — Cricbuzz RapidAPI

| Endpoint | Frequency | Purpose |
|---|---|---|
| `/matches/v1/live` | once at boot, then every 60 s | discover live cricket match, prefer IPL/T20 |
| `/mcenter/v1/{id}` | every 30 s | match meta: teams, status, toss |
| `/mcenter/v1/{id}/scard` | every 5 s | live scorecard (innings, batsmen, bowlers) |
| `/mcenter/v1/{id}/overs` | every 5 s | **primary feed** — bowler/runs/wickets per completed over |
| `/mcenter/v1/{id}/comm` | every 5 s | ball-by-ball commentary (current ball context, banner ticker) |
| `/mcenter/v1/{id}/team/{teamId}` | once on match-pick, refreshed when innings flips | bowling-side squad → list of available bowlers |
| `/mcenter/v1/{id}/hscard` | REPLAY fallback, once | full final scorecard for finished match `41881` |
| `/mcenter/v1/{id}/hcomm` | REPLAY fallback, once | historical commentary for replay |

Skipped: `/teams/*`, `/news/*`, `/stats/*`. Not needed for MVP.

API key in Secret Manager `rapidapi-key`. Backend reads via env var at boot.

## 5. Match selection logic (live-first, replay-fallback)

```python
on_boot():
    live = GET /matches/v1/live
    candidate = pick_match(live)
    if candidate:
        mode = "LIVE"
        match_id = candidate.id
        squad = GET /mcenter/v1/{id}/team/{bowling_team_id}
        start_live_poller()           # every 5 s
    else:
        mode = "REPLAY"
        match_id = 41881              # known finished match
        hscard = GET /mcenter/v1/41881/hscard
        hcomm  = GET /mcenter/v1/41881/hcomm
        overs  = GET /mcenter/v1/41881/overs
        build_over_log(hscard, overs, hcomm)
        start_replay_ticker()         # advance current_over every 30 s

# also: if LIVE poller stops finding a match (e.g., series ended mid-session),
# transition to REPLAY automatically.
```

`pick_match` priority:
1. seriesName contains "IPL" or "Indian Premier League"
2. else any T20 international or T20 league `In Progress`
3. else any match `In Progress`
4. else None → REPLAY fallback

When innings switches (team A done batting, team B starts) in LIVE mode, backend detects via `/scard` and refreshes squad for new bowling side. In REPLAY mode, both innings are pre-loaded.

## 6. Multiplayer model

### Users
- No login. Fan enters a **username** on first visit. Stored in `localStorage`.
- Backend keeps `users: dict[username -> UserState]` in memory.
- `UserState = { total_score: int, overs_answered: int, history: [Decision] }`.

### Decision lifecycle per over

```
1. Backend detects "next over coming up" (over N just completed → N+1 is the question over).
2. Backend opens a "decision window" for over N+1, lasting until over N+1 completes in real life.
3. Frontend (every 3s polling /state) sees question_open=true, over=N+1.
4. Each fan submits POST /decide { username, over: N+1, bowler, field } before the window closes.
   - One submission per (username, over). Late or duplicate → 409.
5. When over N+1 completes in /overs, backend:
   - reads actual_bowler, actual_runs, actual_wickets
   - scores every pending decision
   - appends to each user's history
   - bumps leaderboard
6. /state returns last_result for each user.
```

### Leaderboard
- Sorted by `total_score` desc, then `overs_answered` desc.
- Top 20 returned by `/leaderboard`.
- Updates instantly when scoring runs (next poll picks it up).

### Concurrency
- All writes guarded by a single `asyncio.Lock` in FastAPI. Hackathon scale → fine.

## 7. Scoring (rule-based, deterministic)

```python
score = 0
# bowler match
if user.bowler == actual.bowler:                    score += 30
elif same_archetype(user.bowler, actual.bowler):    score += 10   # both pace, both spin

# outcome bonus (rewards picking bowlers who do well that over)
if actual.runs <= 6:                                score += 10
if actual.wickets >= 1:                             score += 20

# field strategy bonus
if actual.wickets >= 1 and field == "aggressive":   score += 10
elif 7 <= actual.runs <= 11 and field == "balanced": score += 10
elif actual.runs <= 6 and field == "defensive":     score += 10

# max per over = 30 + 10 + 20 + 10 = 70
```

Tactical IQ shown to user = `total_score / overs_answered` (rolling avg).

Archetype determined from `/mcenter/{id}/team/{tid}` `role` field (e.g., "Bowler", "All-rounder") + name heuristic for spinner vs pacer if API doesn't expose it (fallback list of known spinners hardcoded for current IPL season is OK to skip — just compare bowler IDs first).

## 8. LLM explanation — Vertex AI Gemini

- Model: `gemini-2.5-flash`
- Region: `us-central1`
- Auth: Cloud Run runtime SA → `roles/aiplatform.user`
- SDK: `google-cloud-aiplatform` Python
- Called once per (user, over) after scoring. Max 80 output tokens. 3-second timeout. On timeout → static template fallback.

Prompt:
```
You are a cricket tactical analyst. In 2 short sentences, tell the fan if their pick was good or bad and why.

Match: {team_a} vs {team_b}, over {n}, score {runs}/{wickets}.
Fan picked: {fan_bowler} ({fan_archetype}) with {fan_field} field.
Captain bowled: {actual_bowler} ({actual_archetype}).
That over conceded {actual_runs} runs, {actual_wickets} wicket(s).
Fan's tactical score: {score}/70.
```

## 9. API surface (FastAPI)

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | liveness |
| GET | `/state` | match meta, current over, score, decision window status, last_result_for_user (if username query passed) |
| POST | `/decide` | body: `{username, over, bowler_id, field}` → 200 `{accepted: true}` or 409 |
| GET | `/leaderboard` | top 20 users |
| GET | `/me?username=…` | full personal history + tactical IQ |

`/state` is the workhorse — frontend polls this every 3 s.

## 10. Frontend (Next.js)

Single page (`app/page.tsx`).

```
+---------------------------------------------------------+
| AI Cricket Captain Simulator       [username: ____ ]    |
+---------------------------------------------------------+
| MI 142/4 (16.0)  vs  CSK         | Leaderboard          |
| Bowling: Bumrah                  | 1. CricKing  240     |
| Last over: 7 runs, 1 wkt         | 2. AnalystX  198     |
|                                  | 3. you       175     |
+---------------------------------------------------------+
|  >>> Decision: who bowls over 17? <<<                   |
|  ( ) Bumrah   ( ) Coetzee   ( ) Khan   ( ) Spin         |
|  Field:  ( ) Agg   ( ) Bal   ( ) Def     [ Submit ]     |
+---------------------------------------------------------+
| Last result:                                            |
| You picked Bumrah / Aggressive                          |
| Captain bowled Coetzee → 4 runs, 1 wkt                  |
| Score: 40 / 70                                          |
| Gemini: "Solid pace pick under pressure, but Coetzee    |
| was the on-form choice this over."                      |
+---------------------------------------------------------+
```

State machine in UI:
- `WAITING_FOR_MATCH` — no live match found yet, show banner
- `BETWEEN_OVERS` — decision window open, show form
- `OVER_IN_PROGRESS` — form locked, show "Bowling now…" + ticker from `/comm`
- `RESULT_READY` — show last_result block, leaderboard refreshes

Tailwind only. No component library. Polling via `setInterval` + `fetch`.

## 11. GCP resources (minimal)

| Resource | Name | Notes |
|---|---|---|
| Project | `hack2-495514` | exists |
| APIs enabled | run, cloudbuild, artifactregistry, secretmanager, aiplatform, iam, cloudresourcemanager | 7 total |
| Artifact Registry repo | `cricket` | docker, us-central1 |
| Secret | `rapidapi-key` | latest version = current key |
| Service account | `cricket-runtime@hack2-495514.iam.gserviceaccount.com` | roles: `aiplatform.user`, `secretmanager.secretAccessor`, `run.invoker` (none on self) |
| Cloud Run | `cricket-api` | min=1, max=1, 512Mi, 1 vCPU, port 8080, public |
| Cloud Run | `cricket-web` | min=0, max=3, 256Mi, 0.5 vCPU, port 3000, public |

Approx cost during hackathon (a few hours): under $1.

## 12. Repo layout

```
hack2/
├── docs/superpowers/specs/2026-05-06-coaching-simulator-design.md
├── api/
│   ├── main.py            # FastAPI app + routes
│   ├── cricbuzz.py        # RapidAPI client (httpx)
│   ├── match_engine.py    # match selection, polling loop, over detection
│   ├── scoring.py         # deterministic scoring rules
│   ├── llm.py             # Vertex Gemini client + fallback templates
│   ├── state.py           # in-memory store + asyncio.Lock
│   ├── requirements.txt
│   └── Dockerfile
├── web/
│   ├── app/page.tsx
│   ├── app/layout.tsx
│   ├── app/globals.css
│   ├── lib/api.ts
│   ├── package.json
│   ├── tsconfig.json
│   ├── next.config.mjs
│   ├── tailwind.config.ts
│   ├── postcss.config.js
│   └── Dockerfile
└── deploy/
    └── deploy.ps1         # one-shot setup + deploy
```

## 13. Deploy script (`deploy/deploy.ps1`)

1. `gcloud config set project hack2-495514`
2. `gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com aiplatform.googleapis.com iam.googleapis.com cloudresourcemanager.googleapis.com`
3. Create AR repo if not exist: `gcloud artifacts repositories create cricket --repository-format=docker --location=us-central1`
4. Create secret if not exist + add latest version with the key
5. Create runtime SA if not exist
6. Grant SA roles `aiplatform.user`, `secretmanager.secretAccessor`
7. Build + push api image: `gcloud builds submit api/ --tag us-central1-docker.pkg.dev/hack2-495514/cricket/api:v1`
8. Deploy api: `gcloud run deploy cricket-api --image … --region us-central1 --service-account cricket-runtime@… --update-secrets RAPIDAPI_KEY=rapidapi-key:latest --set-env-vars GOOGLE_CLOUD_PROJECT=hack2-495514,VERTEX_LOCATION=us-central1 --min-instances=1 --max-instances=1 --allow-unauthenticated --port 8080`
9. Capture API URL.
10. Build + push web image with `NEXT_PUBLIC_API_URL=<api_url>` baked at build time.
11. Deploy web: `gcloud run deploy cricket-web --image … --region us-central1 --allow-unauthenticated --port 3000`
12. Print final web URL.

## 14. Testing

Manual smoke only.

Demo acceptance:
- Two browser tabs with different usernames.
- Both see same match + same current over.
- Both submit different choices.
- Over completes → both see different scores + same leaderboard ordering.
- Vertex Gemini sentence appears.

## 15. Risks & mitigations

| Risk | Mitigation |
|---|---|
| No live cricket happening at demo time | Replay-mode fallback kicks in automatically using finished match `41881`. UI labels mode as "REPLAY (sample match)" so judges aren't misled. |
| Cricbuzz rate limits | Single shared poller in backend (not per-user). All users read same in-memory state |
| Vertex AI latency / quota | 3 s timeout → fall back to static "Solid pace choice — captain went different but your bowler economy is strong" |
| In-memory state lost on Cloud Run restart | Acceptable for hackathon. min=1 reduces idle restarts |
| RapidAPI key leaked publicly | User accepted risk for testing. Rotate before public demo |

## 16. Open questions

None blocking. Build now after approval.

---

**End of design v2.**
