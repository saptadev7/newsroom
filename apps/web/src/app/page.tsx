import { counts, listStories, queueHealth, type StoryRow } from "@/lib/db";
import { LogoutButton } from "./logout-button";
import { StoryRow as StoryItem } from "./story-row";

export const dynamic = "force-dynamic";

const STATS: { key: string; label: string }[] = [
  { key: "awaiting_approval", label: "Awaiting you" },
  { key: "verified", label: "Verified" },
  { key: "draft_generated", label: "Drafted" },
  { key: "revision_required", label: "Needs revision" },
  { key: "image_generated", label: "Rendered" },
  { key: "published", label: "Published" },
  { key: "rejected", label: "Rejected" },
];

function ageMinutes(iso: string): number {
  return Math.round((Date.now() - new Date(iso).getTime()) / 60000);
}

export default async function Dashboard() {
  let storyCounts: Record<string, number> = {};
  let stories: StoryRow[] = [];
  let health: Awaited<ReturnType<typeof queueHealth>> | null = null;
  let failure: string | null = null;

  try {
    [storyCounts, stories, health] = await Promise.all([counts(), listStories(60), queueHealth()]);
  } catch (error) {
    failure = error instanceof Error ? error.message : String(error);
  }

  const total = Object.values(storyCounts).reduce((a, b) => a + b, 0);
  const waiting = stories.filter((s) => s.status === "awaiting_approval");
  const others = stories.filter((s) => s.status !== "awaiting_approval");
  const newestHeartbeat = health?.workers[0];
  const stale = newestHeartbeat ? ageMinutes(newestHeartbeat.lastSeen) : null;

  return (
    <main className="mx-auto max-w-2xl px-5 pb-24 pt-10">
      <header className="flex items-baseline justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Newsroom</h1>
          <p className="mt-0.5 text-xs text-neutral-500">
            {total} {total === 1 ? "story" : "stories"} tracked
          </p>
        </div>
        <LogoutButton />
      </header>

      {failure ? (
        <div className="mt-6 rounded-lg border border-accent/40 bg-accent/10 p-4 text-sm">
          <p className="font-semibold text-accent">Database unreachable</p>
          <p className="mt-1 break-words text-neutral-300">{failure}</p>
        </div>
      ) : null}

      <section className="mt-6 grid grid-cols-3 gap-2">
        {STATS.map((s) => (
          <div key={s.key} className="rounded-lg border border-line bg-panel px-3 py-3">
            <p className="text-[11px] uppercase tracking-wider text-neutral-500">{s.label}</p>
            <p className="mt-1 text-xl font-semibold tabular-nums">
              {storyCounts[s.key] ?? 0}
            </p>
          </div>
        ))}
      </section>

      <section className="mt-4 rounded-lg border border-line bg-panel px-4 py-3">
        <div className="flex items-center justify-between">
          <p className="text-[11px] uppercase tracking-wider text-neutral-500">Pipeline</p>
          <p className="text-[11px] text-neutral-500">
            {newestHeartbeat
              ? `last tick ${stale} min ago${stale !== null && stale > 25 ? " — late" : ""}`
              : "no tick yet"}
          </p>
        </div>
        <p className="mt-1 font-mono text-[12px] text-neutral-400">
          {health
            ? Object.entries(health.jobs)
                .map(([k, v]) => `${k} ${v}`)
                .join("  ·  ") || "no jobs"
            : "—"}
        </p>
        {stale !== null && stale > 25 ? (
          <p className="mt-1 text-[12px] text-amber-300">
            Scheduled ticks may be disabled or failing. Check Actions.
          </p>
        ) : null}
      </section>

      <section className="mt-8">
        <h2 className="text-[11px] uppercase tracking-wider text-neutral-500">
          Waiting for you
        </h2>
        {waiting.length === 0 ? (
          <p className="mt-2 text-sm text-neutral-500">Nothing needs approval right now.</p>
        ) : (
          <ul className="mt-1">
            {waiting.map((story) => (
              <StoryItem key={story.id} story={story} />
            ))}
          </ul>
        )}
      </section>

      <section className="mt-8">
        <h2 className="text-[11px] uppercase tracking-wider text-neutral-500">Recent</h2>
        {others.length === 0 ? (
          <p className="mt-2 text-sm text-neutral-500">
            No stories yet. Discovery (Phase 2) fills this list.
          </p>
        ) : (
          <ul className="mt-1">
            {others.map((story) => (
              <StoryItem key={story.id} story={story} />
            ))}
          </ul>
        )}
      </section>
    </main>
  );
}
