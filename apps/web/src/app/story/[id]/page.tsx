import Link from "next/link";
import { notFound } from "next/navigation";
import { getStoryDetail } from "@/lib/db";
import {
  StatusBadge,
  Panel,
  SectionHeading,
  istTime,
  relTime,
} from "@/components/ui";

export const dynamic = "force-dynamic";

function checkItems(checks: Record<string, unknown>): { key: string; ok: boolean | null }[] {
  const out: { key: string; ok: boolean | null }[] = [];
  for (const [k, v] of Object.entries(checks)) {
    if (v && typeof v === "object" && !Array.isArray(v)) {
      for (const [kk, vv] of Object.entries(v as Record<string, unknown>)) {
        if (kk === "reasons" || kk === "ok" || kk === "feedback") continue;
        out.push({ key: `${k}.${kk}`, ok: typeof vv === "boolean" ? vv : null });
      }
    } else if (typeof v === "boolean") {
      out.push({ key: k, ok: v });
    }
  }
  return out;
}

function gateReasons(checks: Record<string, unknown>): string[] {
  const gate = checks.gate as { reasons?: unknown } | undefined;
  if (!gate || !Array.isArray(gate.reasons)) return [];
  return gate.reasons.map(String);
}

export default async function StoryPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const detail = await getStoryDetail(id);
  if (!detail) notFound();
  const { story, draft, review, publication, imageUrl, relevance, stance } = detail;

  const checks = review ? checkItems(review.checks) : [];
  const reasons = review ? gateReasons(review.checks) : [];
  const host = (() => {
    try {
      return new URL(story.canonicalUrl).hostname.replace(/^www\./, "");
    } catch {
      return story.canonicalUrl;
    }
  })();

  return (
    <main className="space-y-6">
      <Link href="/stories" className="link-quiet text-xs">
        ← back to stories
      </Link>

      <header className="space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge status={story.status} />
          {story.category ? (
            <span className="rounded-full bg-panel2 px-2 py-0.5 text-[10px] uppercase tracking-wide text-neutral-500">
              {story.category}
            </span>
          ) : null}
          <span className="text-[11px] text-neutral-600">
            discovered {relTime(story.discoveredAt)} · {istTime(story.discoveredAt)} IST
          </span>
        </div>
        <h1 className="font-bengali text-[26px] font-semibold leading-snug tracking-tight text-neutral-50">
          {draft?.headline ?? story.headline ?? story.title}
        </h1>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-neutral-500">
          <span>{story.sourceName ?? host}</span>
          <a
            href={story.canonicalUrl}
            target="_blank"
            rel="noreferrer noopener"
            className="link-quiet break-all"
          >
            {story.canonicalUrl} ↗
          </a>
        </div>
      </header>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_340px]">
        {/* Main column */}
        <div className="space-y-6">
          {draft ? (
            <Panel as="article" className="p-5">
              <SectionHeading
                title={`Draft v${draft.version}`}
                hint={draft.status.replaceAll("_", " ")}
              />
              {draft.dek ? (
                <p className="mb-4 font-bengali text-[17px] leading-8 text-neutral-300">
                  {draft.dek}
                </p>
              ) : null}
              <div className="space-y-4">
                {draft.body.map((p, i) => (
                  <p key={i} className="font-bengali text-[16px] leading-8 text-neutral-200">
                    {p}
                  </p>
                ))}
              </div>
              {draft.body.length === 0 ? (
                <p className="text-sm text-neutral-500">Draft has no body paragraphs yet.</p>
              ) : null}
            </Panel>
          ) : (
            <Panel className="p-5">
              <p className="text-sm text-neutral-500">
                No draft yet. Research and writing run automatically on the next tick.
              </p>
            </Panel>
          )}

          {review ? (
            <Panel className="p-5">
              <SectionHeading
                title="Editorial review"
                right={<StatusBadge status={review.verdict} />}
              />

              {checks.length > 0 ? (
                <div className="flex flex-wrap gap-2">
                  {checks.map((c) => (
                    <span
                      key={c.key}
                      className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-1 text-[11px] ${
                        c.ok === true
                          ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                          : c.ok === false
                            ? "border-rose-500/40 bg-rose-500/10 text-rose-300"
                            : "border-line bg-panel2 text-neutral-400"
                      }`}
                    >
                      <span>{c.ok === true ? "✓" : c.ok === false ? "✕" : "·"}</span>
                      {c.key.replaceAll("_", " ")}
                    </span>
                  ))}
                </div>
              ) : null}

              {reasons.length > 0 ? (
                <div className="mt-4">
                  <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-[0.16em] text-neutral-500">
                    Language gate
                  </p>
                  <ul className="space-y-1.5">
                    {reasons.map((r, i) => (
                      <li
                        key={i}
                        className="rounded-md border border-amber-500/30 bg-amber-500/5 px-2.5 py-1.5 font-mono text-[11px] text-amber-200"
                      >
                        {r}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}

              {review.feedback.length > 0 ? (
                <div className="mt-4">
                  <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-[0.16em] text-neutral-500">
                    Reviewer feedback
                  </p>
                  <ul className="space-y-2">
                    {review.feedback.map((f, i) => (
                      <li
                        key={i}
                        className="flex gap-2 rounded-md border border-rose-500/25 bg-rose-500/5 px-3 py-2 text-[12px] leading-relaxed text-rose-200"
                      >
                        <span className="text-rose-400">●</span>
                        <span className="break-words">{f}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : (
                <p className="mt-4 text-xs text-neutral-500">
                  Reviewer raised no issues with this draft.
                </p>
              )}
            </Panel>
          ) : null}
        </div>

        {/* Right rail */}
        <aside className="space-y-4">
          <Panel className="p-4">
            <SectionHeading title="Card preview" />
            {imageUrl ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={imageUrl}
                alt="Rendered news card"
                className="w-full rounded-lg border border-line"
              />
            ) : story.imagePath ? (
              <div className="rounded-lg border border-dashed border-line/80 px-3 py-8 text-center">
                <p className="text-xs text-neutral-400">Card rendered locally</p>
                <p className="mt-1 break-all text-[10px] text-neutral-600">
                  {story.imagePath}
                </p>
                <p className="mt-2 text-[10px] text-neutral-600">
                  Public image hosting not configured — preview unavailable from the web.
                </p>
              </div>
            ) : (
              <p className="py-4 text-center text-xs text-neutral-500">
                No rendered card yet.
              </p>
            )}
          </Panel>

          {publication ? (
            <Panel className="p-4">
              <SectionHeading title="Publication" />
              <dl className="space-y-2 text-xs">
                <div className="flex justify-between">
                  <dt className="text-neutral-500">Channel</dt>
                  <dd className="text-neutral-200 capitalize">{publication.provider}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-neutral-500">Message</dt>
                  <dd className="font-mono text-neutral-200">#{publication.mediaId}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-neutral-500">Published</dt>
                  <dd className="text-neutral-200">{istTime(publication.publishedAt)} IST</dd>
                </div>
              </dl>
            </Panel>
          ) : null}

          <Panel className="p-4">
            <SectionHeading title="Signals" />
            <dl className="space-y-2 text-xs">
              <div className="flex justify-between">
                <dt className="text-neutral-500">Relevance</dt>
                <dd className="tabular text-neutral-200">{relevance.toFixed(2)}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-neutral-500">Priority</dt>
                <dd className="tabular text-neutral-200">{story.priority}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-neutral-500">Story id</dt>
                <dd className="font-mono text-[10px] text-neutral-500">{story.id.slice(0, 8)}</dd>
              </div>
            </dl>
            {stance.length > 0 ? (
              <div className="mt-3 flex flex-wrap gap-1.5">
                {stance.map((s) => (
                  <span
                    key={s}
                    className="rounded-full border border-line bg-panel2 px-2 py-0.5 text-[10px] text-neutral-400"
                  >
                    {s}
                  </span>
                ))}
              </div>
            ) : null}
          </Panel>
        </aside>
      </div>
    </main>
  );
}
