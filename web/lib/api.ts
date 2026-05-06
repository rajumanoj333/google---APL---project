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

export type LiveTickerMatch = {
  title: string;
  team_1: string;
  score_1: string;
  team_2: string;
  score_2: string;
  status: string;
  status_text: string;
};

export type LiveTicker = {
  season?: string;
  source?: string;
  live_count: number;
  matches: LiveTickerMatch[];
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
  live_ticker: LiveTicker;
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
