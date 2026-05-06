# 🏏 AI Cricket Captain Simulator

> A multiplayer web app that turns passive IPL fans into real-time tactical analysts.
> Every over, you decide who should bowl and what field to set. We score your decisions
> against the captain's actual moves and rank the most cricket-intelligent fans on a
> live leaderboard.

**Built for the Google Cloud + AI hackathon. Deployed on GCP Cloud Run with Vertex AI Gemini.**

---

## 🎯 Live Demo

| | URL |
|---|---|
| **Web (try this)** | https://cricket-web-181195008442.us-central1.run.app |
| API | https://cricket-api-181195008442.us-central1.run.app |
| API health | https://cricket-api-181195008442.us-central1.run.app/health |
| API docs (Swagger) | https://cricket-api-181195008442.us-central1.run.app/docs |

---

## 💡 The Problem We're Solving

Fantasy sports reward **prediction luck** ("will this batter score 50?"). Casual cricket
fans are loud about tactics in the living room — "he should bring on Bumrah!" — but no
platform actually rewards that **tactical intelligence**.

## 🚀 Our Solution

A live coaching simulator with three pillars:

1. **Tactical decisions, not score predictions.** Each over you pick a bowler from the
   bowling side's squad and a field strategy (aggressive / balanced / defensive).
2. **Captain comparison.** When the over completes, we show what the actual captain did
   and grade your call on a 0-70 scale with a transparent breakdown.
3. **Multiplayer leaderboard.** Every fan plays the same live match. The leaderboard
   ranks by **Tactical IQ** = average score per over answered.

## ✨ The Innovation

> *"Fantasy sports reward prediction. We reward cricket intelligence."*

Instead of just showing a score, we use **Vertex AI Gemini** to explain *why* a call was
good or bad — like having a TV commentator review your decision in real time.

---

## 🎮 How to Play (60 seconds)

1. Open https://cricket-web-181195008442.us-central1.run.app
2. Enter any username (e.g. `CaptainCool`).
3. The dashboard shows the live match: **Mumbai Indians vs Chennai Super Kings**
   (offline sample mode — see "Data Source" below).
4. Pick a **bowler** from the 6-player squad.
5. Pick a **field strategy**: Aggressive / Balanced / Defensive.
6. Click **Submit decision** before the over ticks over (~20 seconds in sample mode).
7. After the over completes, see:
   - What the captain actually did
   - Your **0-70 tactical score** with breakdown
   - A **Vertex Gemini AI explanation** of your call
   - Your position climb the leaderboard
8. Repeat for 20 overs. Sample match auto-loops so demos never end.

## 🧪 How to Test (Multiplayer in 2 minutes)

The leaderboard is the killer demo. To prove it's truly multiplayer:

1. Open the web URL in **Tab A** (regular Chrome) → username `coach_alpha`
2. Open the web URL in **Tab B** (Incognito or another browser) → username `coach_beta`
3. Both tabs show the **same match, same over, same bowlers** — they're polling the same
   single backend instance.
4. Tab A picks `Bumrah` + `Aggressive`. Tab B picks `Jadeja` + `Balanced`. Both submit.
5. Wait ~20 seconds for the over to complete.
6. Both tabs simultaneously show:
   - Different per-fan scores (because they made different calls)
   - The same captain truth
   - Both names on the leaderboard, ranked by total score
7. Different Vertex Gemini explanations appear for each user (or static templates if
   the AI call times out — graceful degradation).

You can also smoke-test the API directly:

```bash
curl https://cricket-api-181195008442.us-central1.run.app/health
# → {"ok":true,"mode":"REPLAY"}

curl https://cricket-api-181195008442.us-central1.run.app/state
# → match info, current over, available bowlers

curl https://cricket-api-181195008442.us-central1.run.app/leaderboard
# → top 20 fans by Tactical IQ
```

---

## 🏗️ Architecture

```
                ┌────────────────────────────────────────┐
                │   Multiple fan browsers (any device)   │
                └──────────────┬─────────────────────────┘
                               │  HTTPS (poll every 3 s)
                               ▼
              ┌─────────────────────────────────────────┐
              │   cricket-web  (Cloud Run, Next.js 14)  │
              │   Tailwind UI · React 18 · Standalone   │
              └──────────────┬──────────────────────────┘
                             │  REST / JSON
                             ▼
        ┌─────────────────────────────────────────────────┐
        │  cricket-api  (Cloud Run, FastAPI, min=max=1)   │
        │  · in-memory store (asyncio.Lock)               │
        │  · background match poller / replay ticker      │
        │  · rule-based scoring engine                    │
        └────┬────────────┬──────────────┬────────────────┘
             │            │              │
             ▼            ▼              ▼
    Cricbuzz RapidAPI  Vertex AI    in-memory dict
    (live data)       Gemini       (users & scores)
                      2.5-flash
                      us-central1
```

**Why a single backend instance?** In-memory state stays consistent across all fans.
Hackathon scale (≤100 concurrent users) is well within one instance's limits.

---

## 🛠️ Tech Stack

| Layer | Choice | Why |
|---|---|---|
| Frontend | **Next.js 14** (App Router, TypeScript) | Fast dev, server-side rendering, single-page UX |
| Styling | **Tailwind CSS** | Zero-CSS-debt, judge-friendly polish |
| Backend | **Python FastAPI** | Async by default, automatic OpenAPI docs |
| HTTP | **httpx** | Async HTTP client for RapidAPI |
| LLM | **Vertex AI Gemini 2.5 Flash** | Cheap, fast, 3 s timeout with fallback |
| Data (primary) | **Cricbuzz RapidAPI** | Per-over feed, commentary, full squads |
| Data (fallback) | **IPL-2026-API-Free** (hosted) | Free tier — squads + live ticker when Cricbuzz quota dry |
| Data (offline) | **Bundled mock match** | Demo always works, even with no network |
| State | **In-memory dict + asyncio.Lock** | No DB needed for hackathon |
| Containers | **Docker** (multi-stage builds) | Smaller images, faster deploys |
| Hosting | **Google Cloud Run** | Pay-per-request, scales to zero |
| Secrets | **GCP Secret Manager** | API keys never in code or env files |
| Identity | **GCP IAM service accounts** | Least-privilege Vertex AI access |
| CI/CD | **Google Cloud Build** | Builds + pushes to Artifact Registry |
| Registry | **Artifact Registry** | Hosts both Docker images |

## 📡 Data Sources

### Primary — Cricbuzz RapidAPI

The app's **first-choice** live data source is the [Cricbuzz Cricket](https://rapidapi.com/cricketapilive/api/cricbuzz-cricket)
API on RapidAPI. It's the richest feed: per-over bowler/runs/wickets, ball-by-ball
commentary, full team rosters, scorecards, win probabilities. The simulator's tactical
scoring engine is built around its `/mcenter/{id}/overs` endpoint.

Endpoints used by `cricket-api`:

| Endpoint | Purpose |
|---|---|
| `/matches/v1/live` | Discover the current live IPL match |
| `/mcenter/{id}` | Match meta (teams, status, toss) |
| `/mcenter/{id}/overs` | **Per-over feed** — primary scoring input |
| `/mcenter/{id}/scard` | Live scorecard |
| `/mcenter/{id}/comm` | Ball-by-ball commentary |
| `/mcenter/{id}/team/{tid}` | Bowling-side squad |
| `/mcenter/{id}/hscard`, `/hcomm` | Historical fallback (finished match `41881`) |

Key is stored in **GCP Secret Manager** (`rapidapi-key`) and mounted into Cloud Run via
`--update-secrets`, so it's never in code, env files, or the repo.

### Fallback — [cu-sanjay/IPL-2026-API-Free](https://github.com/cu-sanjay/IPL-2026-API-Free)

The Cricbuzz BASIC tier is **100 requests / month** — easy to exhaust during testing or
multi-fan demos. To stay live during the hackathon without burning paid quota, the app
falls back to the open-source IPL-2026-API-Free project, hosted at
`https://ipl-okn0.onrender.com` (the maintainer's deployment). Backend env var
`CRICKET_DATA_URL` points at it.

Two enrichments are wired from the fallback:

1. **Real squads** — at boot, the backend pulls the current Mumbai Indians roster from
   `/squad/mi`, filters bowlers by `Style`, and uses real IPL 2026 names (Bumrah, Boult,
   Maharaj, Chahar, Shardul Thakur, …) in the decision dropdown.
2. **Live IPL ticker** — a background poller hits `/ipl-2026-live-score-s3` every 60 s
   and exposes the headline scoreboard at `GET /state.live_ticker`. The frontend renders
   this as a thin live banner above the nav whenever IPL matches are actually in
   progress.

If the fallback service is also down, the app degrades to **MOCK mode** using a
hardcoded 20-over MI vs CSK sample baked into the image — so judges can play even with
zero internet.

### Mode-selection logic

```
on boot:
  1. Try Cricbuzz `/matches/v1/live`. If live IPL found → LIVE mode (richest data).
  2. Else, try Cricbuzz `/hscard` / `/hcomm` for match 41881 → REPLAY mode.
  3. Else (or on quota error / 429), switch to MOCK mode using bundled sample data.

independently:
  every 60 s, poll IPL-2026-API-Free for /squad and /ipl-2026-live-score-s3
  → enrich the running mode with real player names and a live banner.
```

This means the simulator **always works for the demo**: paid feed when available, free
hosted feed for nice-to-haves, and bundled mock as the absolute floor.

---

## 🧮 The Scoring Engine

Each over, your decision earns up to **70 points**:

| Rule | Points |
|---|---|
| You picked the **exact same bowler** as the captain | +30 |
| You picked the same **archetype** (pace vs spin) but a different player | +10 |
| The over conceded **≤ 6 runs** (great over) | +10 |
| The over took at least **1 wicket** | +20 |
| Wicket happened AND you set **Aggressive** field | +10 |
| 7-11 runs AND you set **Balanced** field | +10 |
| ≤ 6 runs AND you set **Defensive** field | +10 |

Your **Tactical IQ** = `total_score / overs_answered`.

The rule engine is deterministic and transparent — judges can audit every score.
Vertex AI Gemini *only* explains the score in plain English; it never computes it.
That avoids LLM hallucinations affecting fairness.

## ☁️ GCP Resources Provisioned

| Resource | Name | Purpose |
|---|---|---|
| Project | `hack2-495514` (number 181195008442) | Hackathon project |
| API: Cloud Run | `aiplatform.googleapis.com` | Vertex AI access |
| API: Cloud Run | `run.googleapis.com` | Container hosting |
| API: Cloud Build | `cloudbuild.googleapis.com` | CI/CD pipeline |
| API: Artifact Registry | `artifactregistry.googleapis.com` | Image hosting |
| API: Secret Manager | `secretmanager.googleapis.com` | API key storage |
| Artifact Registry repo | `cricket` (us-central1, docker) | Stores `api:v3` and `web:v1` |
| Secret | `rapidapi-key` | Cricbuzz RapidAPI credentials |
| Service Account | `cricket-runtime@hack2-495514.iam.gserviceaccount.com` | Cloud Run identity |
| IAM role | `roles/aiplatform.user` | Lets backend call Gemini |
| IAM role | `roles/secretmanager.secretAccessor` | Lets backend read the secret |
| Cloud Run service | `cricket-api` (min=1, max=1, 512 Mi) | FastAPI backend |
| Cloud Run service | `cricket-web` (max=3, 512 Mi) | Next.js frontend |
| LLM | Vertex AI Gemini 2.5 Flash, us-central1 | Tactical explanations |

---

## 💻 Local Development

### Backend

```powershell
cd api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Use mock data so you don't burn RapidAPI quota
$env:USE_MOCK = "true"
$env:GOOGLE_CLOUD_PROJECT = "hack2-495514"
$env:VERTEX_LOCATION = "us-central1"
# (optional) $env:RAPIDAPI_KEY = "..."

uvicorn main:app --port 8080 --reload
```

Smoke test: `curl http://localhost:8080/health`

### Frontend

```powershell
cd web
npm install
$env:NEXT_PUBLIC_API_URL = "http://localhost:8080"
npm run dev
```

Open `http://localhost:3000`.

### Deploy from scratch

```powershell
# 1. Build + push API
gcloud builds submit ./api `
  --tag us-central1-docker.pkg.dev/hack2-495514/cricket/api:v3 `
  --project hack2-495514

# 2. Deploy API
gcloud run deploy cricket-api `
  --image us-central1-docker.pkg.dev/hack2-495514/cricket/api:v3 `
  --region us-central1 `
  --service-account cricket-runtime@hack2-495514.iam.gserviceaccount.com `
  --update-secrets RAPIDAPI_KEY=rapidapi-key:latest `
  --set-env-vars "GOOGLE_CLOUD_PROJECT=hack2-495514,VERTEX_LOCATION=us-central1,USE_MOCK=true" `
  --min-instances 1 --max-instances 1 --port 8080 --allow-unauthenticated

# 3. Build + push web (with API URL baked in)
gcloud builds submit ./web `
  --config ./web/cloudbuild.yaml `
  --substitutions "_IMAGE=us-central1-docker.pkg.dev/hack2-495514/cricket/web:v1,_API_URL=https://cricket-api-181195008442.us-central1.run.app"

# 4. Deploy web
gcloud run deploy cricket-web `
  --image us-central1-docker.pkg.dev/hack2-495514/cricket/web:v1 `
  --region us-central1 --port 3000 --allow-unauthenticated
```

---

## 📂 Project Layout

```
hack2/
├── api/                              # Python FastAPI backend
│   ├── main.py                       # Routes + lifespan + CORS
│   ├── settings.py                   # Env-var configuration
│   ├── cricbuzz.py                   # RapidAPI client (httpx)
│   ├── match_engine.py               # Match selection + polling + scoring loop
│   ├── scoring.py                    # Deterministic 0-70 scoring rules
│   ├── llm.py                        # Vertex AI Gemini wrapper + fallback
│   ├── state.py                      # In-memory store with asyncio.Lock
│   ├── mock_data.py                  # Hardcoded sample IPL match
│   ├── requirements.txt
│   └── Dockerfile
│
├── web/                              # Next.js 14 frontend
│   ├── app/
│   │   ├── page.tsx                  # Single-page UI
│   │   ├── layout.tsx
│   │   └── globals.css               # Tailwind base
│   ├── lib/api.ts                    # Typed API client
│   ├── package.json
│   ├── tsconfig.json
│   ├── next.config.mjs               # output: standalone
│   ├── tailwind.config.ts
│   ├── cloudbuild.yaml               # Cloud Build with NEXT_PUBLIC_API_URL build-arg
│   └── Dockerfile                    # Multi-stage Node 20
│
├── docs/superpowers/
│   ├── specs/2026-05-06-coaching-simulator-design.md
│   └── plans/2026-05-06-coaching-simulator.md
│
├── deploy/                           # (deploy scripts)
├── README.md
└── .gitignore
```

---

## 🎤 Pitch in 30 Seconds (for the judges)

> Fantasy sports reward prediction. We reward **cricket intelligence**. Our platform
> turns every passive IPL fan into a real-time tactical analyst. They make captaincy
> calls during the over, get scored against what the actual captain did, and climb a
> shared leaderboard. Backed by Vertex AI Gemini for instant TV-style explanations and
> deployed entirely on Google Cloud Run with Secret Manager and IAM-gated Vertex
> access. Two-hour MVP, 100% serverless, scoped to be expanded with the open-source
> [IPL-2026-API-Free](https://github.com/cu-sanjay/IPL-2026-API-Free) for unlimited
> live data.

---

## 🚧 Known Limitations

- **Single-instance backend** — leaderboard state is in-memory; container restart
  resets all scores. Acceptable for a hackathon demo, would move to Firestore for prod.
- **No authentication** — usernames are trust-based. Anyone could claim "CricKing".
- **Primary data = Cricbuzz RapidAPI**; if that's quota-dry, the app falls back to
  [IPL-2026-API-Free](https://github.com/cu-sanjay/IPL-2026-API-Free)
  (hosted at `https://ipl-okn0.onrender.com`) for squads + live ticker, and finally to
  a bundled mock match if both upstreams are unreachable.
- **Vertex Gemini** has a 3-second timeout; if it doesn't return in time we fall back
  to a hardcoded template so the UI never blocks.

## 📜 License

MIT — feel free to fork, learn, and extend.

## 👤 Author

**Manoj Kasula** ([rajumanoj333](https://github.com/rajumanoj333))
