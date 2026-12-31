import Link from "next/link";
import { notFound } from "next/navigation";
import { getStoryDetail } from "@/lib/db";
import { StoryRow } from "../../story-row";

export const dynamic = "force-dynamic";

export default async function StoryPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const detail = await getStoryDetail(id);
  if (!detail) notFound();
  const { story, draft, review } = detail;

  return (
    <main className="mx-auto max-w-2xl px-5 pb-24 pt-10">
      <Link href="/" className="text-xs text-neutral-500 hover:text-neutral-300">&larr; back</Link>
      <h1 className="mt-4 text-xl font-semibold tracking-tight">Story</h1>
      <p className="mt-1 text-xs text-neutral-500 break-all">{story.canonicalUrl}</p>

      <div className="mt-6">
        <StoryRow story={story} />
      </div>

      {draft ? (
        <section className="mt-8 space-y-4">
          <div>
            <div className="text-[11px] uppercase tracking-wide text-neutral-500">Draft v{draft.version} · {draft.status}</div>
            <h2 className="mt-2 font-bengali text-2xl leading-relaxed text-neutral-100">{draft.headline}</h2>
            {draft.dek ? <p className="mt-2 font-bengali text-base text-neutral-300">{draft.dek}</p> : null}
          </div>
          <div className="space-y-3">
            {draft.body.map((p, i) => (
              <p key={i} className="font-bengali text-[16px] leading-8 text-neutral-200">{p}</p>
            ))}
          </div>
        </section>
      ) : (
        <p className="mt-8 text-sm text-neutral-500">No draft yet.</p>
      )}

      {review ? (
        <section className="mt-8 rounded border border-line/70 p-4">
          <div className="text-[11px] uppercase tracking-wide text-neutral-500">Editorial review · {review.verdict}</div>
          <div className="mt-2 text-sm text-neutral-300">Checks: {JSON.stringify(review.checks)}</div>
          {review.feedback.length ? (
            <ul className="mt-2 list-disc pl-5 text-sm text-rose-300">
              {review.feedback.map((f, i) => <li key={i}>{f}</li>)}
            </ul>
          ) : null}
        </section>
      ) : null}

      {story.imagePath ? (
        <section className="mt-8">
          <div className="text-[11px] uppercase tracking-wide text-neutral-500">Render</div>
          <p className="mt-2 text-xs text-neutral-500 break-all">{story.imagePath}</p>
          <p className="mt-1 text-xs text-neutral-600">(Local render path; public image hosting required before Instagram publish.)</p>
        </section>
      ) : null}
    </main>
  );
}
