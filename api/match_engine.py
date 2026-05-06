import asyncio
from typing import Any
from cricbuzz import CricbuzzClient
from settings import (
    FALLBACK_MATCH_ID, LIVE_POLL_INTERVAL_S,
    REPLAY_TICK_INTERVAL_S, LIVE_DISCOVERY_INTERVAL_S, USE_MOCK,
)
from state import (
    Bowler, OverResult, ScoredDecision, store,
)
from scoring import archetype_for, score_decision
from llm import explain
from mock_data import (
    SAMPLE_TEAM_A, SAMPLE_TEAM_B, SAMPLE_SERIES,
    SAMPLE_BOWLERS, SAMPLE_OVERS,
)
from squad_fetch import fetch_squad_bowlers


def _safe_int(x: Any, default: int = 0) -> int:
    try:
        return int(float(x))
    except Exception:
        return default


def _pick_match(payload: dict) -> dict | None:
    """payload from /matches/v1/live -> return one match dict or None."""
    candidates: list[tuple[int, dict]] = []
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
    groups: list[Any] = []
    if isinstance(players, dict):
        groups = list(players.values())
    elif isinstance(players, list):
        groups = [players]
    for group in groups:
        if not isinstance(group, list):
            continue
        for p in group:
            if not isinstance(p, dict):
                continue
            role = (p.get("role") or "").lower()
            if "bowl" not in role and "all" not in role:
                continue
            pid = str(p.get("id") or p.get("faceImageId") or p.get("name"))
            name = p.get("name") or p.get("fullName") or "Unknown"
            out.append(Bowler(id=pid, name=name, archetype=archetype_for(name, role)))
    seen: set[str] = set()
    uniq: list[Bowler] = []
    for b in out:
        if b.id in seen:
            continue
        seen.add(b.id)
        uniq.append(b)
    return uniq[:6]


def _overs_from_payload(overs_payload: dict) -> list[OverResult]:
    out: list[OverResult] = []
    summaries = (overs_payload or {}).get("overSummaryList") \
        or (overs_payload or {}).get("overSummary") \
        or (overs_payload or {}).get("overSummeryList")
    if not isinstance(summaries, list):
        return out
    for s in summaries:
        if not isinstance(s, dict):
            continue
        over_no = _safe_int(s.get("overNum") or s.get("oNum") or s.get("ovrNbr"))
        bowler_obj = s.get("bowler") if isinstance(s.get("bowler"), dict) else {}
        bowler_id = str(s.get("bowlerId") or bowler_obj.get("id") or s.get("bowlerName") or bowler_obj.get("name") or "")
        bowler_name = s.get("bowlerName") or bowler_obj.get("name") or ""
        runs = _safe_int(s.get("runs") or s.get("rs") or s.get("runsScored"))
        wkts = _safe_int(s.get("wickets") or s.get("wkts") or s.get("wicketsTaken"))
        if over_no <= 0:
            continue
        out.append(OverResult(
            over=over_no, bowler_id=bowler_id or bowler_name or f"over-{over_no}",
            bowler_name=bowler_name or bowler_id or "Unknown",
            runs=runs, wickets=wkts,
        ))
    out.sort(key=lambda o: o.over)
    return out


async def _settle_decisions(new_completed: list[OverResult]) -> None:
    async with store.lock:
        m = store.match
        merged: dict[int, OverResult] = {o.over: o for o in m.completed_overs}
        for o in new_completed:
            merged[o.over] = o
        m.completed_overs = sorted(merged.values(), key=lambda o: o.over)
        if m.completed_overs:
            m.current_over = m.completed_overs[-1].over + 1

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
        bowling_team_id = (info.get("team2") or {}).get("teamId") \
            or (info.get("team2") or {}).get("id")
    if not bowling_team_id:
        return
    try:
        team_payload = await client.team(mid, int(bowling_team_id))
        bowlers = _bowlers_from_team(team_payload)
        if bowlers:
            store.match.available_bowlers = bowlers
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
        store.match.team_a = (mi.get("team1") or {}).get("teamName") \
            or (mi.get("team1") or {}).get("name", "Team A")
        store.match.team_b = (mi.get("team2") or {}).get("teamName") \
            or (mi.get("team2") or {}).get("name", "Team B")
    except Exception as e:
        print(f"[replay] info failed: {e}")
    full: list[OverResult] = []
    try:
        overs_payload = await client.overs(mid)
        full = _overs_from_payload(overs_payload)
    except Exception as e:
        print(f"[replay] overs failed: {e}")
    if not full:
        # synthesize 20 overs from hscard if /overs is empty
        try:
            hs = await client.hscard(mid)
            innings_list = (hs or {}).get("scoreCard") or (hs or {}).get("innings") or []
            for innings_idx, inn in enumerate(innings_list):
                bowlers = (inn.get("bowlerDetails") or {}).get("bowlersData") \
                    or inn.get("bowlers") or []
                if isinstance(bowlers, dict):
                    bowlers = list(bowlers.values())
                for b in bowlers:
                    name = b.get("bowlName") or b.get("name") or "Unknown"
                    overs_done = _safe_int(b.get("overs") or b.get("o"))
                    runs = _safe_int(b.get("runs") or b.get("r"))
                    wkts = _safe_int(b.get("wickets") or b.get("w"))
                    per_over_runs = runs // max(overs_done, 1) if overs_done else 0
                    for k in range(overs_done):
                        full.append(OverResult(
                            over=len(full) + 1,
                            bowler_id=name,
                            bowler_name=name,
                            runs=per_over_runs,
                            wickets=(1 if k == 0 and wkts > 0 else 0),
                        ))
                if len(full) >= 20:
                    break
        except Exception as e:
            print(f"[replay] hscard fallback failed: {e}")

    seen_b: dict[str, Bowler] = {}
    for o in full:
        if o.bowler_id and o.bowler_id not in seen_b:
            seen_b[o.bowler_id] = Bowler(
                id=o.bowler_id, name=o.bowler_name or o.bowler_id,
                archetype=archetype_for(o.bowler_name or ""),
            )
    store.match.available_bowlers = list(seen_b.values())[:6]

    if not full:
        print("[replay] no overs available, aborting replay loop")
        store.match.mode = "WAITING"
        return

    # set current_over to over 1 immediately so users can vote on the first over
    store.match.current_over = 1
    for o in full:
        await asyncio.sleep(REPLAY_TICK_INTERVAL_S)
        await _settle_decisions([o])
        store.match.score = f"after over {o.over}"


async def mock_loop() -> None:
    """Self-contained replay using bundled sample data + optional real squad fetch."""
    print("[mock_loop] starting offline sample match")
    store.match.mode = "REPLAY"
    store.match.match_id = 0
    store.match.series_name = SAMPLE_SERIES
    store.match.team_a = SAMPLE_TEAM_A
    store.match.team_b = SAMPLE_TEAM_B

    real_bowlers = await fetch_squad_bowlers("mi")
    if real_bowlers:
        print(f"[mock_loop] using {len(real_bowlers)} real MI bowlers from squad API")
        store.match.available_bowlers = real_bowlers
    else:
        print("[mock_loop] real squad unavailable, using hardcoded sample bowlers")
        store.match.available_bowlers = list(SAMPLE_BOWLERS)

    store.match.current_over = 1
    store.match.completed_overs = []
    cumulative_runs = 0
    cumulative_wkts = 0
    for o in SAMPLE_OVERS:
        await asyncio.sleep(REPLAY_TICK_INTERVAL_S)
        cumulative_runs += o.runs
        cumulative_wkts += o.wickets
        store.match.score = f"{cumulative_runs}/{cumulative_wkts} ({o.over}.0 ov)"
        await _settle_decisions([o])
    print("[mock_loop] sample match finished, looping again")
    # restart so demo never ends
    await asyncio.sleep(REPLAY_TICK_INTERVAL_S)
    store.match.completed_overs = []
    store.match.current_over = 1
    await mock_loop()


def _is_quota_error(exc: Exception) -> bool:
    s = str(exc).lower()
    return "429" in s or "exceeded" in s or "quota" in s or "monthly" in s


async def live_loop(client: CricbuzzClient) -> None:
    if USE_MOCK:
        await mock_loop()
        return
    while True:
        try:
            picked = await client.live_matches()
            chosen = _pick_match(picked)
            if not chosen:
                print("[live_loop] no live match found, switching to REPLAY")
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
            if store.match.current_over == 0:
                store.match.current_over = 1
            consecutive_failures = 0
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
                    consecutive_failures = 0
                except Exception as e:
                    print(f"[live_loop] poll error: {e}")
                    consecutive_failures += 1
                    if _is_quota_error(e) or consecutive_failures >= 5:
                        print("[live_loop] giving up on live, switching to mock_loop")
                        await mock_loop()
                        return
                await asyncio.sleep(LIVE_POLL_INTERVAL_S)
        except Exception as e:
            print(f"[live_loop] outer error: {e}")
            if _is_quota_error(e):
                await mock_loop()
                return
            await asyncio.sleep(LIVE_DISCOVERY_INTERVAL_S)
