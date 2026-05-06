import httpx
from typing import Any
from settings import RAPIDAPI_KEY, RAPIDAPI_HOST, RAPIDAPI_BASE

_HEADERS = {
    "x-rapidapi-key": (RAPIDAPI_KEY or "").strip(),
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
