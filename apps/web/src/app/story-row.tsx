"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";

export type Story = {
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

const CHIPS: Record<string, string> = {
  awaiting_approval: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  approved: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  published: "bg-emerald-600/20 text-emerald-200 border-emerald-600/40",
  rejected: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  verification_failed: "bg-rose-500/15 text-rose-300 border-rose-500/30",
};

function chipClass(status: string): string {
  return CHIPS[status] ?? "bg-neutral-500/10 text-neutral-400 border-neutral-600/40";
}

function when(iso: string): string {
  const d = new Date(iso);
  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "Asia/Kolkata",
  }).format(d);
}

export function StoryRow({ story }: { story: Story }) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function decide(decision: "approved" | "rejected") {
    setBusy(true);
    setError(null);
    const response = await fetch("/api/decide", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ storyId: story.id, decision }),
    });
    setBusy(false);
    if (!response.ok) {
      const body = (await response.json().catch(() => ({}))) as { error?: string };
      setError(body.error ?? "failed");
      return;
    }
    startTransition(() => router.refresh());
  }

  const canDecide = story.status === "awaiting_approval";

  return (
    <li className="border-b border-line/70 py-4 last:border-0">
      <div className="flex flex-wrap items-center gap-2">
        <span className={`rounded-full border px-2 py-0.5 text-[11px] uppercase tracking-wide ${chipClass(story.status)}`}>
          {story.status.replaceAll("_", " ")}
        </span>
        {story.category ? (
          <span className="text-[11px] text-neutral-500">{story.category}</span>
        ) : null}
        <span className="text-[11px] text-neutral-600">{when(story.discoveredAt)} IST</span>
      </div>

      <p className="mt-2 font-bengali text-[17px] leading-relaxed text-neutral-100">
        {story.headline ?? story.title}
      </p>

      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-[12px] text-neutral-500">
        <a
          href={story.canonicalUrl}
          target="_blank"
          rel="noreferrer noopener"
          className="truncate underline-offset-4 hover:text-neutral-300 hover:underline"
        >
          {story.sourceName ?? new URL(story.canonicalUrl).hostname}
        </a>
        {story.imagePath ? (
          <a href={story.imagePath} target="_blank" rel="noreferrer" className="hover:text-neutral-300">
            view image
          </a>
        ) : null}
      </div>

      {canDecide ? (
        <div className="mt-3 flex items-center gap-2">
          <button
            onClick={() => decide("approved")}
            disabled={busy || pending}
            className="rounded-md bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-ink disabled:opacity-40"
          >
            {busy || pending ? "…" : "Approve"}
          </button>
          <button
            onClick={() => decide("rejected")}
            disabled={busy || pending}
            className="rounded-md border border-line px-3 py-1.5 text-xs font-semibold text-neutral-300 disabled:opacity-40"
          >
            Reject
          </button>
          {error ? <span className="text-xs text-accent">{error}</span> : null}
        </div>
      ) : null}
    </li>
  );
}
