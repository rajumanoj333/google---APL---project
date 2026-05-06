"""Background poller that fetches headline live IPL scores from cricket-data svc."""
import asyncio
import httpx
from settings import CRICKET_DATA_URL, LIVE_TICKER_INTERVAL_S
from state import store


async def live_ticker_loop() -> None:
    if not CRICKET_DATA_URL:
        print("[ticker] CRICKET_DATA_URL not set, skipping")
        return
    url = f"{CRICKET_DATA_URL}/ipl-2026-live-score-s3"
    async with httpx.AsyncClient(timeout=15.0) as client:
        while True:
            try:
                r = await client.get(url)
                r.raise_for_status()
                payload = r.json()
                store.live_ticker = _summarize(payload)
            except Exception as e:
                print(f"[ticker] fetch failed: {e}")
                store.live_ticker = None
            await asyncio.sleep(LIVE_TICKER_INTERVAL_S)


def _summarize(payload: dict) -> dict | None:
    """Reduce the cricket-data payload to a small object the frontend can render."""
    matches = (payload or {}).get("matches") or {}
    items: list[dict] = []
    if isinstance(matches, dict):
        for v in matches.values():
            if not isinstance(v, dict):
                continue
            items.append({
                "title": v.get("title") or "",
                "team_1": v.get("team_1") or "",
                "score_1": v.get("score_1") or "",
                "team_2": v.get("team_2") or "",
                "score_2": v.get("score_2") or "",
                "status": v.get("status") or "",
                "status_text": v.get("status_text") or "",
            })
    elif isinstance(matches, list):
        for v in matches:
            if isinstance(v, dict):
                items.append({
                    "title": v.get("title") or "",
                    "team_1": v.get("team_1") or "",
                    "score_1": v.get("score_1") or "",
                    "team_2": v.get("team_2") or "",
                    "score_2": v.get("score_2") or "",
                    "status": v.get("status") or "",
                    "status_text": v.get("status_text") or "",
                })
    return {
        "season": payload.get("season"),
        "source": payload.get("source"),
        "live_count": payload.get("live_count") or len(items),
        "matches": items,
    }
