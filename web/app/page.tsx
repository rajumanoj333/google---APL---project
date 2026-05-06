"use client";

import { useEffect, useMemo, useState } from "react";
import { decide, getLeaderboard, getState, LeaderRow, StateResp } from "../lib/api";

const FIELDS = ["aggressive", "balanced", "defensive"] as const;

export default function Page() {
  const [username, setUsername] = useState<string>("");
  const [usernameInput, setUsernameInput] = useState<string>("");
  const [state, setState] = useState<StateResp | null>(null);
  const [leader, setLeader] = useState<LeaderRow[]>([]);
  const [bowlerId, setBowlerId] = useState<string>("");
  const [fieldChoice, setFieldChoice] = useState<typeof FIELDS[number]>("balanced");
  const [submitting, setSubmitting] = useState(false);
  const [err, setErr] = useState<string>("");

  useEffect(() => {
    const u = typeof window !== "undefined" ? localStorage.getItem("username") : null;
    if (u) setUsername(u);
  }, []);

  useEffect(() => {
    if (!username) return;
    let alive = true;
    const tick = async () => {
      try {
        const [s, l] = await Promise.all([getState(username), getLeaderboard()]);
        if (!alive) return;
        setState(s);
        setLeader(l.users);
      } catch (e: any) {
        setErr(e?.message ?? "fetch failed");
      }
    };
    tick();
    const id = setInterval(tick, 3000);
    return () => { alive = false; clearInterval(id); };
  }, [username]);

  const canSubmit = useMemo(
    () => !!username && !!state && state.decision_open && !!bowlerId && submitting === false,
    [username, state, bowlerId, submitting]
  );

  async function onSetUsername() {
    const u = usernameInput.trim();
    if (!u) return;
    localStorage.setItem("username", u);
    setUsername(u);
  }

  async function onSubmit() {
    if (!state || !username) return;
    setSubmitting(true);
    setErr("");
    try {
      await decide({
        username, over: state.current_over,
        bowler_id: bowlerId, field: fieldChoice,
      });
      setBowlerId("");
    } catch (e: any) {
      setErr(e?.message ?? "submit failed");
    } finally {
      setSubmitting(false);
    }
  }

  if (!username) {
    return (
      <main className="max-w-md mx-auto p-8">
        <h1 className="text-3xl font-bold mb-6">AI Cricket Captain Simulator</h1>
        <p className="mb-4 text-slate-300">Pick a username to start playing.</p>
        <div className="flex gap-2">
          <input
            value={usernameInput}
            onChange={(e) => setUsernameInput(e.target.value)}
            placeholder="Username"
            className="flex-1 rounded bg-slate-800 px-3 py-2 outline-none"
            maxLength={24}
          />
          <button
            onClick={onSetUsername}
            className="rounded bg-emerald-600 px-4 py-2 font-semibold hover:bg-emerald-500"
          >
            Enter
          </button>
        </div>
      </main>
    );
  }

  return (
    <main className="max-w-5xl mx-auto p-6 space-y-6">
      <header className="flex items-center justify-between">
        <h1 className="text-2xl md:text-3xl font-bold">AI Cricket Captain Simulator</h1>
        <div className="text-sm text-slate-400">
          Playing as <span className="text-emerald-400 font-semibold">{username}</span>
        </div>
      </header>

      <div className="grid md:grid-cols-3 gap-6">
        <section className="md:col-span-2 rounded-lg bg-slate-900 p-5 space-y-3">
          <div className="flex items-center justify-between">
            <div className="text-xs uppercase tracking-widest text-slate-400">
              {state?.mode ?? "..."} &middot; {state?.series_name || "—"}
            </div>
            <div className="text-xs text-slate-500">match #{state?.match_id ?? "—"}</div>
          </div>
          <div className="text-2xl font-bold">
            {state?.team_a} <span className="text-slate-500">vs</span> {state?.team_b}
          </div>
          <div className="text-lg text-emerald-300">{state?.score || "waiting..."}</div>
          <div className="text-sm text-slate-400">
            Current decision over: <b>{state?.current_over ?? "—"}</b>
          </div>

          <div className="border-t border-slate-800 pt-4 mt-2">
            <h2 className="font-semibold mb-3">Who bowls over {state?.current_over ?? "?"}?</h2>
            {state && state.available_bowlers.length === 0 && (
              <div className="text-slate-500 text-sm">Loading squad...</div>
            )}
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
              {state?.available_bowlers.map((b) => (
                <button
                  key={b.id}
                  onClick={() => setBowlerId(b.id)}
                  className={`rounded px-3 py-2 text-left text-sm border ${
                    bowlerId === b.id
                      ? "border-emerald-500 bg-emerald-900/30"
                      : "border-slate-800 bg-slate-800 hover:bg-slate-700"
                  }`}
                >
                  <div className="font-semibold">{b.name}</div>
                  <div className="text-xs text-slate-400">{b.archetype}</div>
                </button>
              ))}
            </div>

            <h3 className="font-semibold mt-4 mb-2">Field strategy</h3>
            <div className="flex gap-2">
              {FIELDS.map((f) => (
                <button
                  key={f}
                  onClick={() => setFieldChoice(f)}
                  className={`rounded px-3 py-1.5 text-sm capitalize border ${
                    fieldChoice === f
                      ? "border-emerald-500 bg-emerald-900/30"
                      : "border-slate-800 bg-slate-800 hover:bg-slate-700"
                  }`}
                >
                  {f}
                </button>
              ))}
            </div>

            <button
              disabled={!canSubmit}
              onClick={onSubmit}
              className="mt-4 rounded bg-emerald-600 disabled:bg-slate-700 disabled:text-slate-500 px-5 py-2 font-semibold hover:bg-emerald-500"
            >
              {submitting
                ? "Submitting..."
                : state?.decision_open
                ? "Submit decision"
                : "Waiting for next over..."}
            </button>
            {err && <div className="text-red-400 text-sm mt-2">{err}</div>}
          </div>

          {state?.last_result && (
            <div className="border-t border-slate-800 pt-4 mt-2 space-y-1">
              <div className="text-xs uppercase tracking-widest text-slate-400">
                Last over result
              </div>
              <div className="text-sm">
                You picked <b>{state.last_result.fan_bowler}</b> ({state.last_result.fan_field}).
                Captain bowled <b>{state.last_result.actual_bowler}</b> →{" "}
                {state.last_result.actual_runs} runs, {state.last_result.actual_wickets} wkt.
              </div>
              <div className="text-emerald-300 font-bold text-lg">
                Score: {state.last_result.score} / 70
              </div>
              <div className="text-slate-300 text-sm italic">
                &ldquo;{state.last_result.explanation}&rdquo;
              </div>
            </div>
          )}
        </section>

        <aside className="rounded-lg bg-slate-900 p-5">
          <h2 className="font-bold mb-3">Leaderboard</h2>
          {leader.length === 0 && <div className="text-slate-500 text-sm">No players yet.</div>}
          <ol className="space-y-1.5">
            {leader.map((u, i) => (
              <li
                key={u.username}
                className={`flex justify-between text-sm ${
                  u.username === username ? "text-emerald-300 font-semibold" : ""
                }`}
              >
                <span>{i + 1}. {u.username}</span>
                <span>
                  {u.total_score}{" "}
                  <span className="text-slate-500">({u.tactical_iq} IQ)</span>
                </span>
              </li>
            ))}
          </ol>
        </aside>
      </div>
    </main>
  );
}
