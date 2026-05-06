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
      <main className="relative z-10 min-h-screen flex items-center justify-center px-6">
        <div className="w-full max-w-lg rise" style={{ ["--d" as any]: "100ms" }}>
          <div className="chip mb-8">
            <span className="w-1.5 h-1.5 rounded-full bg-[var(--gold)] live-dot" />
            Live · Tactical Sim
          </div>
          <h1 className="serif text-[clamp(56px,9vw,108px)] leading-[0.92] mb-6">
            Captain's <span className="italic-serif text-[var(--gold)]">Call.</span>
          </h1>
          <p className="text-[var(--ivory-mute)] text-lg max-w-md mb-10 leading-relaxed">
            Every over you make the call — bowler, field, gut.
            We score you against the captain. Climb the IQ board.
          </p>
          <div className="flex items-end gap-3">
            <input
              value={usernameInput}
              onChange={(e) => setUsernameInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && onSetUsername()}
              placeholder="your handle"
              className="field-input flex-1"
              maxLength={24}
            />
            <button onClick={onSetUsername} className="btn-primary">
              Take the call →
            </button>
          </div>
          <div className="mt-12 text-xs tracking-[0.2em] uppercase text-[var(--mute)]">
            Powered by Vertex AI Gemini · Cloud Run
          </div>
        </div>
      </main>
    );
  }

  const mode = state?.mode ?? "—";
  const liveColor = mode === "LIVE" ? "var(--crimson)" : mode === "REPLAY" ? "var(--gold)" : "var(--mute)";

  return (
    <main className="relative z-10 max-w-6xl mx-auto px-6 lg:px-10 py-8 lg:py-14">
      {/* live ticker */}
      {state?.live_ticker && state.live_ticker.matches.length > 0 && (
        <div className="rise mb-6 surface-quiet px-5 py-3 flex items-center gap-4 overflow-hidden">
          <span className="chip" style={{ color: "var(--crimson)" }}>
            <span className="w-1.5 h-1.5 rounded-full live-dot" style={{ background: "var(--crimson)" }} />
            IPL Live
          </span>
          <div className="flex gap-8 mono text-sm text-[var(--ivory-mute)] whitespace-nowrap overflow-x-auto">
            {state.live_ticker.matches.map((m, i) => (
              <div key={i} className="flex items-center gap-3">
                <span className="text-[var(--ivory)]">{m.team_1}</span>
                <span className="text-[var(--gold)]">{m.score_1}</span>
                <span className="text-[var(--mute)]">vs</span>
                <span className="text-[var(--ivory)]">{m.team_2}</span>
                <span className="text-[var(--gold)]">{m.score_2}</span>
                {m.status_text && (
                  <span className="italic-serif text-xs text-[var(--mute)]">— {m.status_text}</span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* nav */}
      <nav className="flex items-center justify-between mb-12 lg:mb-20 rise">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-full border border-[var(--line-2)] flex items-center justify-center serif text-[var(--gold)] text-lg">C</div>
          <div className="serif text-xl tracking-tight">Captain's Call</div>
        </div>
        <div className="flex items-center gap-3">
          <div className="chip" style={{ color: liveColor }}>
            <span className="w-1.5 h-1.5 rounded-full live-dot" style={{ background: liveColor }} />
            {mode}
          </div>
          <div className="chip">
            <span className="w-1 h-1 rounded-full bg-[var(--ivory-mute)]" />
            {username}
          </div>
        </div>
      </nav>

      {/* hero */}
      <section className="grid lg:grid-cols-12 gap-10 lg:gap-16 mb-14 lg:mb-20">
        <div className="lg:col-span-7 rise" style={{ ["--d" as any]: "120ms" }}>
          <div className="text-xs tracking-[0.24em] uppercase text-[var(--mute)] mb-6">
            Over {state?.current_over ?? "—"} · {state?.series_name || "Hackathon Sample"}
          </div>
          <h1 className="serif text-[clamp(48px,8vw,108px)] leading-[0.92] mb-6">
            {state?.team_a ?? "Team A"} <span className="italic-serif text-[var(--gold)]">vs</span><br />
            {state?.team_b ?? "Team B"}
          </h1>
          <div className="mono text-2xl text-[var(--ivory)] tabular-nums">
            {state?.score || "waiting for first ball…"}
          </div>
        </div>

        <aside className="lg:col-span-5 rise" style={{ ["--d" as any]: "240ms" }}>
          <div className="surface p-7 lg:p-8 h-full flex flex-col justify-between">
            <div>
              <div className="text-xs tracking-[0.24em] uppercase text-[var(--mute)] mb-4">Decision window</div>
              <div className="flex items-baseline gap-3">
                <span className="serif text-7xl text-[var(--gold)] leading-none">{state?.current_over ?? "—"}</span>
                <span className="text-[var(--ivory-mute)] text-sm">over to call</span>
              </div>
            </div>
            <div className="divider my-6" />
            <div className="flex items-center justify-between text-sm">
              <span className="text-[var(--ivory-mute)]">Status</span>
              <span className={state?.decision_open ? "text-[var(--gold)]" : "text-[var(--mute)]"}>
                {state?.decision_open ? "● open · submit your call" : "○ locked · waiting for next over"}
              </span>
            </div>
          </div>
        </aside>
      </section>

      {/* main grid */}
      <section className="grid lg:grid-cols-12 gap-8">
        {/* decision panel */}
        <div className="lg:col-span-8 space-y-10">
          {/* bowler picker */}
          <div className="rise" style={{ ["--d" as any]: "320ms" }}>
            <div className="flex items-baseline justify-between mb-5">
              <h2 className="serif text-3xl">Pick a bowler.</h2>
              <span className="text-xs tracking-[0.2em] uppercase text-[var(--mute)]">
                {state?.available_bowlers.length ?? 0} options
              </span>
            </div>
            {state && state.available_bowlers.length === 0 && (
              <div className="text-[var(--mute)] text-sm italic-serif">Loading squad…</div>
            )}
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {state?.available_bowlers.map((b, i) => (
                <button
                  key={b.id}
                  onClick={() => setBowlerId(b.id)}
                  className={`bowler-card rise ${bowlerId === b.id ? "selected" : ""}`}
                  style={{ ["--d" as any]: `${360 + i * 60}ms` }}
                >
                  <div className="flex items-start justify-between mb-2">
                    <div className="text-[10px] tracking-[0.22em] uppercase text-[var(--mute)] mono">
                      #{String(i + 1).padStart(2, "0")}
                    </div>
                    {bowlerId === b.id && (
                      <div className="text-[var(--gold)] text-xs italic-serif">selected</div>
                    )}
                  </div>
                  <div className="serif text-2xl leading-tight">{b.name}</div>
                  <div className="text-xs text-[var(--ivory-mute)] mt-1 capitalize">{b.archetype}</div>
                </button>
              ))}
            </div>
          </div>

          {/* field strategy */}
          <div className="rise" style={{ ["--d" as any]: "420ms" }}>
            <div className="flex items-baseline justify-between mb-5">
              <h2 className="serif text-3xl">Set the field.</h2>
              <span className="text-xs tracking-[0.2em] uppercase text-[var(--mute)]">choose one</span>
            </div>
            <div className="flex gap-2">
              {FIELDS.map((f) => (
                <button
                  key={f}
                  onClick={() => setFieldChoice(f)}
                  className={`field-pill ${fieldChoice === f ? "active" : ""}`}
                >
                  {f}
                </button>
              ))}
            </div>
          </div>

          {/* submit */}
          <div className="rise flex items-center justify-between gap-6 flex-wrap" style={{ ["--d" as any]: "500ms" }}>
            <div className="text-sm text-[var(--ivory-mute)] max-w-sm">
              {bowlerId
                ? <>You're calling <span className="italic-serif text-[var(--ivory)]">{state?.available_bowlers.find(b => b.id === bowlerId)?.name}</span> with a <span className="italic-serif text-[var(--ivory)]">{fieldChoice}</span> field.</>
                : <span className="italic-serif text-[var(--mute)]">Pick a bowler to lock in your call.</span>}
            </div>
            <button disabled={!canSubmit} onClick={onSubmit} className="btn-primary">
              {submitting ? "Sending…" : state?.decision_open ? "Submit decision" : "Awaiting over…"}
            </button>
          </div>
          {err && <div className="text-[var(--crimson)] text-sm italic-serif">{err}</div>}

          {/* last result */}
          {state?.last_result && (
            <div className="surface p-8 lg:p-10 rise" style={{ ["--d" as any]: "120ms" }}>
              <div className="flex items-start justify-between mb-6 flex-wrap gap-4">
                <div>
                  <div className="text-xs tracking-[0.24em] uppercase text-[var(--mute)] mb-2">Verdict · last over</div>
                  <div className="serif text-3xl">
                    The captain bowled <span className="italic-serif text-[var(--gold)]">{state.last_result.actual_bowler}</span>.
                  </div>
                </div>
                <div className="text-right">
                  <div className="score-num">{state.last_result.score}</div>
                  <div className="text-xs tracking-[0.2em] uppercase text-[var(--mute)] mono">/ 70 points</div>
                </div>
              </div>

              <div className="grid sm:grid-cols-3 gap-4 mb-6">
                <Stat label="Your call" value={state.last_result.fan_bowler} sub={state.last_result.fan_field} />
                <Stat label="Runs conceded" value={String(state.last_result.actual_runs)} mono />
                <Stat label="Wickets" value={String(state.last_result.actual_wickets)} mono />
              </div>

              <div className="divider mb-6" />
              <div className="flex gap-4">
                <div className="serif text-3xl text-[var(--gold)] leading-none">"</div>
                <p className="italic-serif text-xl text-[var(--ivory)] leading-snug max-w-2xl">
                  {state.last_result.explanation}
                </p>
              </div>
            </div>
          )}
        </div>

        {/* leaderboard */}
        <aside className="lg:col-span-4 rise" style={{ ["--d" as any]: "440ms" }}>
          <div className="surface p-7 lg:sticky lg:top-8">
            <div className="flex items-baseline justify-between mb-5">
              <h2 className="serif text-2xl">Tactical IQ</h2>
              <span className="text-xs tracking-[0.2em] uppercase text-[var(--mute)] mono">
                {leader.length} fans
              </span>
            </div>
            {leader.length === 0 && (
              <div className="text-[var(--mute)] text-sm italic-serif py-8 text-center">
                The board is empty. Be first.
              </div>
            )}
            <div>
              {leader.map((u, i) => (
                <div
                  key={u.username}
                  className={`leader-row slide-in ${u.username === username ? "you" : ""}`}
                  style={{ ["--d" as any]: `${i * 50}ms` }}
                >
                  <div className="rank mono text-sm text-[var(--mute)] tabular-nums">
                    {String(i + 1).padStart(2, "0")}
                  </div>
                  <div className="truncate">
                    {u.username}
                    {u.username === username && <span className="ml-1.5 italic-serif text-xs text-[var(--gold)]">— you</span>}
                  </div>
                  <div className="text-right mono text-sm tabular-nums">
                    {u.total_score}
                    <span className="text-[var(--mute)] ml-1">·{u.tactical_iq}</span>
                  </div>
                </div>
              ))}
            </div>
            <div className="divider my-5" />
            <div className="text-[11px] tracking-[0.2em] uppercase text-[var(--mute)] leading-relaxed">
              Score = your call vs the captain's actual move. IQ = score per over answered.
            </div>
          </div>
        </aside>
      </section>

      <footer className="mt-20 pt-10 border-t border-[var(--line)] flex items-center justify-between flex-wrap gap-4 text-xs tracking-[0.2em] uppercase text-[var(--mute)]">
        <span>Cloud Run · Vertex AI Gemini · FastAPI</span>
        <span className="italic-serif normal-case tracking-normal text-sm">
          Reward intelligence, not luck.
        </span>
      </footer>
    </main>
  );
}

function Stat({ label, value, sub, mono }: { label: string; value: string; sub?: string; mono?: boolean }) {
  return (
    <div className="surface-quiet p-4">
      <div className="text-[10px] tracking-[0.22em] uppercase text-[var(--mute)] mb-2">{label}</div>
      <div className={`${mono ? "mono text-2xl" : "serif text-2xl"} text-[var(--ivory)] leading-none capitalize`}>
        {value}
      </div>
      {sub && <div className="text-xs text-[var(--ivory-mute)] mt-1.5 capitalize italic-serif">{sub}</div>}
    </div>
  );
}
