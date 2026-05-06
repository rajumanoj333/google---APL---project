from __future__ import annotations
import asyncio
from dataclasses import dataclass, field
from typing import Literal, Optional

Mode = Literal["LIVE", "REPLAY", "WAITING"]
FieldChoice = Literal["aggressive", "balanced", "defensive"]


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
    field: FieldChoice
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
        self.live_ticker: Optional[dict] = None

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
