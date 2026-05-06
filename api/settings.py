import os

PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT", "hack2-495514")
VERTEX_LOCATION = os.getenv("VERTEX_LOCATION", "us-central1")
RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY", "")
RAPIDAPI_HOST = "cricbuzz-cricket.p.rapidapi.com"
RAPIDAPI_BASE = f"https://{RAPIDAPI_HOST}"
FALLBACK_MATCH_ID = int(os.getenv("FALLBACK_MATCH_ID", "41881"))
LIVE_POLL_INTERVAL_S = int(os.getenv("LIVE_POLL_INTERVAL_S", "30"))
REPLAY_TICK_INTERVAL_S = int(os.getenv("REPLAY_TICK_INTERVAL_S", "30"))
LIVE_DISCOVERY_INTERVAL_S = int(os.getenv("LIVE_DISCOVERY_INTERVAL_S", "300"))
USE_MOCK = os.getenv("USE_MOCK", "false").lower() == "true"
CRICKET_DATA_URL = os.getenv("CRICKET_DATA_URL", "").rstrip("/")
LIVE_TICKER_INTERVAL_S = int(os.getenv("LIVE_TICKER_INTERVAL_S", "60"))
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*").split(",")
