# google---APL---project

AI Cricket Captain Simulator — multiplayer hackathon MVP.

Fans pick a bowler and field strategy each over of a cricket match, get scored against the captain's actual move, and rank on a shared leaderboard.

## Stack

- Python FastAPI backend
- Next.js 14 + Tailwind frontend
- Vertex AI Gemini for tactical explanations
- Cricbuzz RapidAPI for live match data (with offline mock fallback)
- Deployed on GCP Cloud Run (project `hack2-495514`)

## Live URLs

- Web: https://cricket-web-181195008442.us-central1.run.app
- API: https://cricket-api-181195008442.us-central1.run.app

## Local dev

```bash
# Backend
cd api
python -m venv .venv && .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:RAPIDAPI_KEY="<your_key>"; $env:USE_MOCK="true"
uvicorn main:app --port 8080

# Frontend
cd web
npm install
$env:NEXT_PUBLIC_API_URL="http://localhost:8080"
npm run dev
```

## Deploy

See `deploy/deploy.ps1` and `docs/superpowers/specs/2026-05-06-coaching-simulator-design.md`.
