import Link from "next/link";
import { listStoriesFiltered } from "@/lib/db";
import { StoryRow } from "../story-row";
import { PageHeader, SectionHeading, EmptyState } from "@/components/ui";

export const dynamic = "force-dynamic";

const TABS: { key: string; label: string }[] = [
  { key: "all", label: "All" },
  { key: "live", label: "Live" },
  { key: "review", label: "Review" },
  { key: "rendered", label: "Rendered" },
  { key: "published", label: "Published" },
  { key: "closed", label: "Closed" },
];

const PAGE_SIZE = 24;

function hrefFor(group: string, q: string, page: number): string {
  const params = new URLSearchParams();
  if (group && group !== "all") params.set("group", group);
  if (q) params.set("q", q);
  if (page > 1) params.set("page", String(page));
  const qs = params.toString();
  return qs ? `/stories?${qs}` : "/stories";
}

export default async function StoriesPage({
  searchParams,
}: {
  searchParams: Promise<{ group?: string; q?: string; page?: string }>;
}) {
  const sp = await searchParams;
  const group = sp.group && TABS.some((t) => t.key === sp.group) ? sp.group : "all";
  const q = (sp.q ?? "").trim();
  const page = Math.max(1, Number(sp.page ?? "1") || 1);
  const offset = (page - 1) * PAGE_SIZE;

  let result: Awaited<ReturnType<typeof listStoriesFiltered>> | null = null;
  let failure: string | null = null;
  try {
    result = await listStoriesFiltered({ group, q, limit: PAGE_SIZE, offset });
  } catch (e) {
    failure = e instanceof Error ? e.message : String(e);
  }

  const total = result?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <main className="space-y-6">
      <PageHeader
        eyebrow="Archive"
        title="Stories"
        subtitle={result ? `${total.toLocaleString()} stor${total === 1 ? "y" : "ies"} in this view` : "—"}
      />

      <form action="/stories" method="get" className="flex flex-wrap items-center gap-2">
        {group !== "all" ? <input type="hidden" name="group" value={group} /> : null}
        <input
          type="search"
          name="q"
          defaultValue={q}
          placeholder="Search headlines and titles…"
          className="field max-w-md flex-1"
        />
        <button type="submit" className="btn">
          Search
        </button>
        {q ? (
          <Link href={hrefFor(group, "", 1)} className="link-quiet text-xs">
            clear
          </Link>
        ) : null}
      </form>

      <nav className="flex flex-wrap gap-2">
        {TABS.map((t) => {
          const on = t.key === group;
          return (
            <Link
              key={t.key}
              href={hrefFor(t.key, q, 1)}
              className={`rounded-full border px-3 py-1.5 text-xs font-medium transition-colors ${
                on
                  ? "border-accent/50 bg-accent/15 text-rose-200"
                  : "border-line bg-panel text-neutral-400 hover:border-neutral-600 hover:text-neutral-200"
              }`}
            >
              {t.label}
            </Link>
          );
        })}
      </nav>

      {failure ? (
        <div className="rounded-lg border border-accent/40 bg-accent/10 p-4 text-sm">
          <p className="font-semibold text-accent">Could not load stories</p>
          <p className="mt-1 break-words text-neutral-300">{failure}</p>
        </div>
      ) : null}

      {result && result.rows.length === 0 ? (
        <EmptyState title="No stories match this view." hint="Try another tab or clear the search." />
      ) : null}

      {result && result.rows.length > 0 ? (
        <section>
          <SectionHeading title="Results" hint={`Page ${page} of ${pages}`} />
          <ul className="divide-y divide-line/60">
            {result.rows.map((story) => (
              <li key={story.id} className="py-4">
                <StoryRow story={story} />
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {pages > 1 ? (
        <nav className="flex items-center justify-between pt-2 text-xs text-neutral-500">
          {page > 1 ? (
            <Link href={hrefFor(group, q, page - 1)} className="btn">
              ← Previous
            </Link>
          ) : (
            <span />
          )}
          <span>
            {page} / {pages}
          </span>
          {page < pages ? (
            <Link href={hrefFor(group, q, page + 1)} className="btn">
              Next →
            </Link>
          ) : (
            <span />
          )}
        </nav>
      ) : null}
    </main>
  );
}
