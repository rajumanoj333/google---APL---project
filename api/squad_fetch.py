"""Pull real IPL 2026 squads from the hosted IPL-2026-API-Free instance."""
import httpx
from settings import CRICKET_DATA_URL
from state import Bowler
from scoring import archetype_for


async def fetch_squad_bowlers(team_code: str) -> list[Bowler]:
    """Return up to 6 bowlers from the squad endpoint. Empty list on any failure."""
    if not CRICKET_DATA_URL:
        return []
    url = f"{CRICKET_DATA_URL}/squad/{team_code}"
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.get(url)
            r.raise_for_status()
            payload = r.json()
    except Exception as e:
        print(f"[squad_fetch] {team_code} failed: {e}")
        return []
    out: list[Bowler] = []
    squad = (payload or {}).get("squad") or {}
    for key, p in squad.items():
        if not isinstance(p, dict):
            continue
        name = p.get("Name") or ""
        style = (p.get("Style") or "")
        if "Bowl" not in style:
            continue
        out.append(Bowler(
            id=f"{team_code}_{key}".replace(" ", "_"),
            name=name,
            archetype=archetype_for(name, ""),
        ))
    seen: set[str] = set()
    uniq: list[Bowler] = []
    for b in out:
        if b.name in seen:
            continue
        seen.add(b.name)
        uniq.append(b)
    return uniq[:6]
