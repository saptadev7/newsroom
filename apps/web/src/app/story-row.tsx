"use client";

import Link from "next/link";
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

const TONE: Record<string, string> = {
  published: "border-emerald-500/40 bg-emerald-500/10 text-emerald-300",
  approved: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
  awaiting_approval: "border-amber-500/40 bg-amber-500/10 text-amber-300",
  revision_required: "border-rose-500/40 bg-rose-500/10 text-rose-300",
  rejected: "border-rose-500/40 bg-rose-500/10 text-rose-300",
  verification_failed: "border-rose-500/40 bg-rose-500/10 text-rose-300",
  image_generated: "border-violet-500/40 bg-violet-500/10 text-violet-300",
  design_pending: "border-violet-500/30 bg-violet-500/10 text-violet-300",
  editorial_review: "border-sky-500/40 bg-sky-500/10 text-sky-300",
  writing_pending: "border-amber-500/30 bg-amber-500/10 text-amber-300",
  draft_generated: "border-amber-500/30 bg-amber-500/10 text-amber-300",
  researching: "border-blue-500/40 bg-blue-500/10 text-blue-300",
  research_pending: "border-blue-500/30 bg-blue-500/10 text-blue-300",
  verified: "border-indigo-500/40 bg-indigo-500/10 text-indigo-300",
  archived: "border-neutral-700 bg-neutral-800/40 text-neutral-500",
};

function chipClass(status: string): string {
  return TONE[status] ?? "border-neutral-700 bg-neutral-800/40 text-neutral-400";
}

function relTime(iso: string): string {
  const diff = (Date.now() - new Date(iso).getTime()) / 1000;
  if (diff < 60) return "just now";
  if (diff < 3600) return `${Math.round(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.round(diff / 3600)}h ago`;
  return `${Math.round(diff / 86400)}d ago`;
}

function host(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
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
    <article className="group relative">
      <div className="flex flex-wrap items-center gap-2">
        <span className={`chip ${chipClass(story.status)}`}>
          <span className="h-1 w-1 rounded-full bg-current" />
          {story.status.replaceAll("_", " ")}
        </span>
        {story.category ? (
          <span className="rounded-full bg-panel2 px-2 py-0.5 text-[10px] uppercase tracking-wide text-neutral-500">
            {story.category}
          </span>
        ) : null}
        <span className="text-[11px] text-neutral-600">{relTime(story.discoveredAt)}</span>
        {story.imagePath ? (
          <span className="text-[11px] text-violet-400/80">card rendered</span>
        ) : null}
      </div>

      <Link
        href={`/story/${story.id}`}
        className="mt-2 block font-bengali text-[18px] font-medium leading-relaxed text-neutral-100 transition-colors group-hover:text-white sm:text-[19px]"
      >
        {story.headline ?? story.title}
      </Link>

      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-[12px] text-neutral-500">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-1 w-1 rounded-full bg-neutral-600" />
          {story.sourceName ?? host(story.canonicalUrl)}
        </span>
        <a
          href={story.canonicalUrl}
          target="_blank"
          rel="noreferrer noopener"
          className="link-quiet truncate max-w-[240px]"
          onClick={(e) => e.stopPropagation()}
        >
          original ↗
        </a>
        <Link href={`/story/${story.id}`} className="link-quiet ml-auto">
          open →
        </Link>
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
            className="btn"
          >
            Reject
          </button>
          {error ? <span className="text-xs text-accent">{error}</span> : null}
        </div>
      ) : null}
    </article>
  );
}
