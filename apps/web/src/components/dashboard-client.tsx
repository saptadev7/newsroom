"use client";

import Link from "next/link";
import { useState } from "react";
import { StoryRow } from "@/app/story-row";
import {
  PageHeader,
  SectionHeading,
  Panel,
  EmptyState,
  KpiCard,
  StatusBadge,
  ChartCard,
  istTime,
  istDate,
} from "@/components/ui";

type Health = {
  jobs: Record<string, number>;
  workers: { worker: string; lastSeen: string; note: string }[];
};

type Story = {
  id: string;
  title: string;
  canonicalUrl: string;
  status: string;
  category: string | null;
  priority: number;
  discoveredAt: string;
  sourceName: string | null;
  headline: string | null;
  imagePath: string | null;
};

type DashboardProps = {
  storyCounts: Record<string, number>;
  stories: Story[];
  health: Health | null;
  failure: string | null;
};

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

export default function DashboardClient({ storyCounts, stories, health, failure }: DashboardProps) {
  const total = Object.values(storyCounts).reduce((a, b) => a + b, 0);
  const waiting = stories.filter((s) => s.status === "awaiting_approval");
  const others = stories.filter((s) => s.status !== "awaiting_approval");
  const newestHeartbeat = health?.workers[0];
  const stale = newestHeartbeat ? ageMinutes(newestHeartbeat.lastSeen) : null;
  const totalJobs = Object.values(health?.jobs ?? {}).reduce((a, b) => a + b, 0);

  return (
    <main className="space-y-8">
      <PageHeader
        eyebrow="Dashboard"
        title="Newsroom"
        subtitle={`${total} ${total === 1 ? "story" : "stories"} tracked · Hindu Watch`}
        right={
          <div className="flex items-center gap-2">
            <div className="rounded-lg border border-line px-3 py-1.5 text-xs text-neutral-400">
              {istDate()} · IST
            </div>
          </div>
        }
      />

      {failure ? (
        <div className="rounded-lg border border-accent/40 bg-accent/10 p-4 text-sm">
          <p className="font-semibold text-accent">Database unreachable</p>
          <p className="mt-1 break-words text-neutral-300">{failure}</p>
        </div>
      ) : null}

      {/* KPIs */}
      <section className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <KpiCard
          label="Published"
          value={String(storyCounts.published ?? 0)}
          hint="cards posted to Telegram"
          tone="good"
        />
        <KpiCard
          label="In pipeline"
          value={String(
            Object.entries(storyCounts).reduce((sum, [k, v]) => {
              if (k === "archived" || k === "published" || k === "rejected") return sum;
              return sum + v;
            }, 0)
          )}
          hint="not yet published or closed"
        />
        <KpiCard
          label="Needs revision"
          value={String(storyCounts.revision_required ?? 0)}
          hint="drafts sent back by reviewer"
          tone={storyCounts.revision_required ? "warn" : "good"}
        />
        <KpiCard
          label="Awaiting you"
          value={String(storyCounts.awaiting_approval ?? 0)}
          hint={waiting.length ? `${waiting.length} need approval` : "nothing pending"}
          tone={waiting.length ? "warn" : "good"}
        />
      </section>

      {/* Pipeline strip */}
      <section className="grid grid-cols-2 lg:grid-cols-3 gap-3">
        <ChartCard title="Stories by status">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
            {STATS.map((s) => (
              <div key={s.key} className="rounded-lg border border-line/80 bg-panel/80 px-3 py-3">
                <p className="text-[10px] uppercase tracking-wider text-neutral-500">{s.label}</p>
                <p className="mt-1 text-[20px] font-semibold tabular-nums text-neutral-100">
                  {storyCounts[s.key] ?? 0}
                </p>
              </div>
            ))}
          </div>
        </ChartCard>

        <ChartCard title="Tick window">
          <div className="rounded-lg border px-3 py-3 text-center">
            <p className="text-[10px] uppercase tracking-wider text-neutral-500 mb-1">
              Scheduled ticks
            </p>
            <span className="inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold border-neutral-700 bg-neutral-800/40 text-neutral-400">
              <span className="h-1.5 w-1.5 rounded-full bg-current" />
              {stale === null ? "IDLE" : stale > 25 ? "STALE" : "LIVE"}
            </span>
            <p className="mt-1.5 text-[11px] text-neutral-500">
              {stale === null
                ? "No heartbeat yet"
                : stale > 25
                  ? `Heartbeat ${stale} min old — ticks not running`
                  : `Heartbeat ${stale} min ago`}
            </p>
          </div>
        </ChartCard>

        <ChartCard title="Queued jobs">
          <div className="rounded-lg border px-3 py-3 text-center">
            <p className="text-[10px] uppercase tracking-wider text-neutral-500 mb-1">
              Jobs in queue
            </p>
            <p className="mt-1 text-[20px] font-semibold tabular-nums text-neutral-100">
              {totalJobs}
            </p>
            <p className="mt-1 text-[11px] text-neutral-500">
              {totalJobs === 0 ? "idle" : "claimed each tick"}
            </p>
          </div>
        </ChartCard>
      </section>

      {/* Waiting for you */}
      <section>
        <SectionHeading title="Waiting for you" hint="Approve or reject drafts before they publish" right={
          <Link href="/stories" className="text-[11px] underline-offset-4 hover:text-neutral-300">
            all stories →
          </Link>
        } />
        {waiting.length === 0 ? (
          <EmptyState
            title="Nothing needs approval right now."
            hint="Approved drafts move to rendering → publishing."
          />
        ) : (
          <ul className="mt-1 divide-y divide-line/60">
            {waiting.map((story) => (
              <li key={story.id} className="py-4">
                <StoryRow story={story} />
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* Recent stories */}
      <section>
        <SectionHeading title="Recent" hint="Tap a headline to open its draft, review, and rendered card" right={
          <Link href="/stories" className="text-[11px] underline-offset-4 hover:text-neutral-300">
            all stories →
          </Link>
        } />
        {others.length === 0 ? (
          <EmptyState title="No stories yet." hint="Discovery fills this list on each tick." />
        ) : (
          <ul className="mt-1 divide-y divide-line/60">
            {others.map((story) => (
              <li key={story.id} className="py-4">
                <StoryRow story={story} />
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  );
}
