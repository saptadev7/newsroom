"use client";

import { useEffect, useState } from "react";
import { LogoutButton } from "@/app/logout-button";

type HealthIssue = { kind: string; message: string };
type JobRow = { id: string; kind: string; status: string; attempts: number; maxAttempts: number; lockedBy: string | null; lockedAt: string | null; lastError: string | null; runAfter: string; createdAt: string };
type StuckStory = { id: string; status: string; title: string; jobKind: string | null; jobStatus: string | null };
type DraftReview = { id: string; version: number; status: string; headline: string | null; verdict: string | null; feedback: string[]; checks: Record<string, unknown>; reviewedAt: string | null };
type Publication = { storyId: string; title: string; mediaId: string; provider: string; publishedAt: string };
type Worker = { worker: string; lastSeen: string; note: string };

type Health = {
  ok: boolean;
  issues: HealthIssue[];
  now: string;
  tickWindowOpen: boolean;
  nextTick: string | null;
  jobsByStatus: Record<string, number>;
  jobsByKind: Record<string, Record<string, number>>;
  dueNow: Record<string, number>;
  running: JobRow[];
  staleRunning: JobRow[];
  dead: Array<{ kind: string; lastError: string | null; updatedAt: string }>;
  storiesByStatus: Record<string, number>;
  stuck: StuckStory[];
  drafts: DraftReview[];
  publications: Publication[];
  lastPublished: string | null;
  workers: Worker[];
  staleWorkers: Worker[];
};

function age(iso: string | null): string {
  if (!iso) return "never";
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 60) return `${Math.round(s)}s ago`;
  if (s < 3600) return `${Math.round(s / 60)}m ago`;
  return `${Math.round(s / 3600)}h ago`;
}

function whenIST(iso: string): string {
  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit",
    timeZone: "Asia/Kolkata",
  }).format(new Date(iso));
}

function chip(status: string) {
  const map: Record<string, string> = {
    published: "bg-emerald-600/20 text-emerald-200 border-emerald-600/40",
    approved: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
    awaiting_approval: "bg-amber-500/15 text-amber-300 border-amber-500/30",
    revision_required: "bg-rose-500/15 text-rose-300 border-rose-500/30",
    rejected: "bg-rose-500/15 text-rose-300 border-rose-500/30",
    researching: "bg-blue-500/15 text-blue-300 border-blue-500/30",
    writing_pending: "bg-blue-500/15 text-blue-300 border-blue-500/30",
    editorial_review: "bg-indigo-500/15 text-indigo-300 border-indigo-500/30",
    image_generated: "bg-violet-500/15 text-violet-300 border-violet-500/30",
    dead: "bg-neutral-700/20 text-neutral-400 border-neutral-600/40",
    running: "bg-blue-500/20 text-blue-200 border-blue-500/40",
    pending: "bg-neutral-500/10 text-neutral-400 border-neutral-600/40",
  };
  return map[status] ?? "bg-neutral-500/10 text-neutral-400 border-neutral-600/40";
}

async function fetchHealth(): Promise<Health> {
  const r = await fetch("/api/health", { cache: "no-store" });
  if (!r.ok) throw new Error(`health endpoint ${r.status}`);
  return (await r.json()) as unknown as Health;
}

export default function MonitorClient({
  initialHealth,
  error: initialError,
}: {
  initialHealth: Health | null;
  error: string | null;
}) {
  const [health, setHealth] = useState<Health | null>(initialHealth);
  const [error, setError] = useState<string | null>(initialError);
  const [refreshing, setRefreshing] = useState(false);

  const load = async () => {
    try {
      setHealth(await fetchHealth());
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  useEffect(() => {
    load();
    const t = setInterval(load, 30000);
    return () => clearInterval(t);
  }, []);

  const handleRefresh = async () => {
    setRefreshing(true);
    await load();
    setRefreshing(false);
  };

  if (!health) {
    return (
      <main className="mx-auto max-w-5xl px-5 pb-24 pt-10">
        <header className="flex items-baseline justify-between">
          <div>
            <h1 className="text-xl font-semibold tracking-tight">Live pipeline</h1>
            <p className="mt-0.5 text-xs text-neutral-500">Hindu Watch newsroom health</p>
          </div>
          <LogoutButton />
        </header>
        {error ? (
          <div className="mt-6 rounded-lg border border-accent/40 bg-accent/10 p-4 text-sm">
            <p className="font-semibold text-accent">Unable to read pipeline</p>
            <p className="mt-1 break-words text-neutral-300">{error}</p>
          </div>
        ) : (
          <div className="mt-8 text-center text-neutral-500 text-sm">loading…</div>
        )}
      </main>
    );
  }

  const totalJobs = Object.values(health.jobsByStatus).reduce((a, b) => a + b, 0);
  const dueTotal = Object.values(health.dueNow).reduce((a, b) => a + b, 0);
  const lastPubAge = health.lastPublished ? age(health.lastPublished) : "never";
  const nextTick = health.nextTick ? new Date(health.nextTick) : null;
  const nextTickStr = nextTick ? whenIST(nextTick.toISOString()) + " IST" : "—";

  return (
    <main className="mx-auto max-w-5xl px-5 pb-24 pt-10">
      <header className="flex items-baseline justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Live pipeline</h1>
          <p className="mt-0.5 text-xs text-neutral-500">
            Auto-refreshes every 30 s · now {whenIST(health.now)} IST
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={handleRefresh}
            disabled={refreshing}
            className="rounded-md border border-line px-3 py-1.5 text-xs font-semibold text-neutral-300 disabled:opacity-50"
          >
            {refreshing ? "…" : "refresh"}
          </button>
          <LogoutButton />
        </div>
      </header>

      <section className={`mt-6 rounded-lg border px-4 py-3 ${
        health.ok
          ? "border-emerald-500/30 bg-emerald-500/10"
          : "border-accent/40 bg-accent/10"
      }`}>
        <div className="flex items-start gap-3">
          <span className={`mt-0.5 font-semibold ${
            health.ok ? "text-emerald-400" : "text-accent"
          }`}>{health.ok ? "OK" : "DEGRADED"}</span>
          <p className="text-sm text-neutral-200 leading-relaxed">
            {health.ok
              ? "Pipeline idle — nothing stuck."
              : health.issues.map((i) => i.message).join(" · ")}
          </p>
        </div>
      </section>

      <section className="mt-6 grid grid-cols-2 md:grid-cols-4 gap-3">
        <StatCard label="Jobs queued/running" value={totalJobs.toString()} hint={dueTotal > 0 ? `${dueTotal} due now` : "none due"} />
        <StatCard label="Tick window" value={health.tickWindowOpen ? "OPEN" : "CLOSED"} hint={`next ~${nextTickStr}`} />
        <StatCard label="Last card published" value={lastPubAge} hint={health.lastPublished ? whenIST(health.lastPublished) : "—"} />
        <StatCard label="Workers" value={health.workers.length.toString()} hint={health.staleWorkers.length ? `${health.staleWorkers.length} stale` : "all fresh"} />
      </section>

      {!health.ok && (
        <section className="mt-6 rounded-lg border border-accent/40 bg-accent/10 p-4">
          <h2 className="text-[11px] uppercase tracking-wider text-accent mb-3">Issues</h2>
          <ul className="text-sm space-y-2 text-neutral-200">
            {health.issues.map((i, idx) => (
              <li key={idx} className="flex gap-2">
                <span className="text-accent">●</span>
                <span>{i.message}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="mt-8">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-[11px] uppercase tracking-wider text-neutral-500">Jobs by status</h2>
        </div>
        <div className="grid grid-cols-3 md:grid-cols-6 gap-2">
          {Object.entries(health.jobsByStatus).map(([k, v]) => (
            <div key={k} className="rounded-lg border border-line bg-panel px-3 py-3">
              <p className="text-[11px] uppercase tracking-wider text-neutral-500">{k.replaceAll("_", " ")}</p>
              <p className="mt-1 text-xl font-semibold tabular-nums text-neutral-100">{v}</p>
            </div>
          ))}
        </div>
        {Object.keys(health.jobsByKind).length > 0 && (
          <div className="mt-4">
            <h3 className="text-[11px] uppercase tracking-wider text-neutral-500 mb-2">by kind / status</h3>
            <table className="w-full text-[12px] border-collapse">
              <thead>
                <tr className="text-neutral-500 border-b border-line/50">
                  {["kind", ...Object.keys(health.jobsByKind[Object.keys(health.jobsByKind)[0]] || {})].map((h) => (
                    <th key={h} className="text-left pb-2 font-normal">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {Object.entries(health.jobsByKind).map(([kind, byStatus]) => (
                  <tr key={kind} className="border-b border-line/40 last:border-0">
                    <td className="py-2 font-mono text-neutral-300">{kind}</td>
                    {Object.values(byStatus).map((v, i) => (
                      <td key={i} className="py-2 tabular-nums text-neutral-100">{v}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {dueTotal > 0 && (
        <section className="mt-6 rounded-lg border border-amber-500/40 bg-amber-500/10 p-4">
          <h2 className="text-[11px] uppercase tracking-wider text-amber-300 mb-3">Due now (claimable by tick)</h2>
          <ul className="text-sm space-y-1 text-neutral-200 font-mono">
            {Object.entries(health.dueNow).map(([k, v]) => (
              <li key={k}>{k}: {v}</li>
            ))}
          </ul>
        </section>
      )}

      {(health.running.length || health.dead.length) && (
        <section className="mt-8 grid grid-cols-2 md:grid-cols-4 gap-4">
          {health.running.length && (
            <div className="col-span-full rounded-lg border border-line bg-panel p-4">
              <h2 className="text-[11px] uppercase tracking-wider text-neutral-500 mb-3">Running jobs</h2>
              <table className="w-full text-[12px]">
                <thead>
                  <tr className="text-neutral-500 border-b border-line/50">
                    <th className="text-left pb-2 font-normal">kind</th>
                    <th className="text-left pb-2 font-normal">locked by</th>
                    <th className="text-right pb-2 font-normal">attempts</th>
                    <th className="text-left pb-2 font-normal">since</th>
                    <th className="text-left pb-2 font-normal">error</th>
                  </tr>
                </thead>
                <tbody>
                  {health.running.map((j) => (
                    <tr key={j.id} className="border-b border-line/40 last:border-0">
                      <td className="py-2 font-mono text-neutral-300">{j.kind}</td>
                      <td className="py-2 text-neutral-400">{j.lockedBy ?? "—"}</td>
                      <td className="py-2 text-right tabular-nums text-neutral-200">{j.attempts}</td>
                      <td className="py-2 text-neutral-200">{age(j.lockedAt)}</td>
                      <td className="py-2 text-accent/70 truncate max-w-xs">{j.lastError ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {health.dead.length && (
            <div className="col-span-full rounded-lg border border-accent/40 bg-accent/10 p-4">
              <h2 className="text-[11px] uppercase tracking-wider text-accent mb-3">Dead jobs (recent)</h2>
              <ul className="text-sm space-y-2">
                {health.dead.map((j, i) => (
                  <li key={i} className="flex justify-between">
                    <span className="font-mono text-neutral-300">{j.kind}</span>
                    <span className="text-accent truncate">{j.lastError ?? "—"}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}

      <section className="mt-8">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-[11px] uppercase tracking-wider text-neutral-500">Stories by status</h2>
        </div>
        <div className="grid grid-cols-3 md:grid-cols-6 gap-2 mb-4">
          {Object.entries(health.storiesByStatus).map(([k, v]) => (
            <div key={k} className="rounded-lg border border-line bg-panel px-3 py-3">
              <p className="text-[11px] uppercase tracking-wider text-neutral-500">{k.replaceAll("_", " ")}</p>
              <p className="mt-1 text-xl font-semibold tabular-nums text-neutral-100">{v}</p>
            </div>
          ))}
        </div>
        {health.stuck.length > 0 && (
          <div className="rounded-lg border border-accent/40 bg-accent/10 p-4">
            <h2 className="text-[11px] uppercase tracking-wider text-accent mb-3">Stuck stories (no live job)</h2>
            <ul className="text-sm space-y-2">
              {health.stuck.map((s) => (
                <li key={s.id} className="flex justify-between items-start">
                  <div>
                    <div className="font-mono text-neutral-300 truncate max-w-[220px]">{s.id}</div>
                    <div className="text-[11px] text-neutral-500 mt-0.5">{whenIST(new Date().toISOString())}</div>
                  </div>
                  <span className={`rounded-full border px-2 py-0.5 text-[11px] uppercase tracking-wide ${chip(s.status)}`}>
                    {s.status.replaceAll("_", " ")}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </section>

      <section className="mt-8">
        <h2 className="text-[11px] uppercase tracking-wider text-neutral-500 mb-3">Recent drafts + reviews</h2>
        {health.drafts.length === 0 ? (
          <p className="text-sm text-neutral-500">No drafts yet.</p>
        ) : (
          <ul className="space-y-3">
            {health.drafts.map((d) => {
              const failed = d.verdict === "needs_revision" || d.verdict === "rejected";
              return (
                <li key={d.id} className={`rounded-lg border p-3 ${failed ? "border-accent/40 bg-accent/5" : "border-line bg-panel"}`}>
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="font-mono text-[11px] text-neutral-500">{d.id}</div>
                      <div className="mt-1 text-sm font-semibold text-neutral-100 truncate max-w-[46vw]">{d.headline ?? "(no headline)"}</div>
                      <div className="mt-1 flex gap-2 text-[11px]">
                        <span className={`rounded-full border px-2 py-0 text-[10px] uppercase tracking-wide ${chip(d.status ?? "draft")}`}>
                          {d.status?.replaceAll("_", " ")}
                        </span>
                        <span className={`rounded-full border px-2 py-0 text-[10px] uppercase tracking-wide ${failed ? "border-rose-500/40 text-rose-400 bg-rose-500/5" : "border-emerald-500/30 text-emerald-400 bg-emerald-500/5"}`}>
                          {d.verdict?.replaceAll("_", " ") ?? "—"}
                        </span>
                        <span className="text-neutral-600">{age(d.reviewedAt)}</span>
                      </div>
                    </div>
                  </div>
                  {d.feedback.length && (
                    <div className="mt-3 text-xs text-accent/80 space-y-1">
                      {d.feedback.map((f, i) => (
                        <div key={i} className="break-words">· {f}</div>
                      ))}
                    </div>
                  )}
                  {Object.keys(d.checks).length && (
                    <div className="mt-2 flex flex-wrap gap-2 text-[10px]">
                      {Object.entries(d.checks).map(([key, val]) => (
                        <span key={key} className={`rounded border px-1.5 py-0 ${
                          val === true ? "border-emerald-500/40 text-emerald-400 bg-emerald-500/5" : "border-neutral-600/40 text-neutral-500 bg-neutral-900/40"
                        }`}>
                          {key}: {String(val)}
                        </span>
                      ))}
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </section>

      <section className="mt-8">
        <h2 className="text-[11px] uppercase tracking-wider text-neutral-500 mb-3">Recent cards published (Telegram)</h2>
        {health.publications.length === 0 ? (
          <p className="text-sm text-neutral-500">No cards published yet.</p>
        ) : (
          <ul className="space-y-2 text-sm">
            {health.publications.map((p) => (
              <li key={p.mediaId} className="flex items-start justify-between gap-3">
                <div>
                  <div className="font-mono text-neutral-300 truncate max-w-[38vw]">{p.title}</div>
                  <div className="mt-0.5 text-[11px] text-neutral-500">msg {p.mediaId} · {p.provider}</div>
                </div>
                <span className="text-neutral-500">{age(p.publishedAt)}</span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="mt-8">
        <h2 className="text-[11px] uppercase tracking-wider text-neutral-500 mb-3">Workers / heartbeat</h2>
        {health.workers.length === 0 ? (
          <p className="text-sm text-neutral-500">No heartbeat rows.</p>
        ) : (
          <ul className="space-y-2 text-sm">
            {health.workers.map((w) => {
              const stale = health.staleWorkers.some((s) => s.worker === w.worker);
              return (
                <li key={w.worker} className={`flex justify-between items-start ${stale ? "text-accent/80" : ""}`}>
                  <div>
                    <div className="font-mono text-neutral-300 truncate max-w-[30vw]">{w.worker}</div>
                    <div className="mt-0.5 text-[11px] text-neutral-500">{w.note}</div>
                  </div>
                  <span className={`text-[11px] ${stale ? "text-accent font-semibold" : "text-emerald-400"}`}>
                    {age(w.lastSeen)}
                  </span>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </main>
  );
}

function StatCard({ label, value, hint }: { label: string; value: string; hint: string }) {
  const bad =
    hint.includes("stale") ||
    hint.includes("due now") ||
    value === "CLOSED" ||
    (value !== "never" && /^\d+m ago$/.test(value) && Number(value.replace("m ago", "")) > 180);
  return (
    <div className={`rounded-lg border p-3 ${bad ? "border-accent/40 bg-accent/10" : "border-line bg-panel"}`}>
      <p className="text-[11px] uppercase tracking-wider text-neutral-500">{label}</p>
      <p className="mt-1 text-xl font-semibold tabular-nums text-neutral-100">{value}</p>
      <p className="mt-1 text-[11px] text-neutral-500">{hint}</p>
    </div>
  );
}
