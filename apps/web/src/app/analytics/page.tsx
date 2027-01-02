import Link from "next/link";
import { getAnalytics, type AnalyticsSnapshot } from "@/lib/db";
import {
  PageHeader,
  KpiCard,
  ChartCard,
  BarChart,
  Donut,
  Funnel,
  HBar,
  EmptyState,
  chartPalette,
  pct,
} from "@/components/ui";

export const dynamic = "force-dynamic";

const RANGES = [
  { key: "24h", label: "24 h" },
  { key: "7d", label: "7 days" },
  { key: "30d", label: "30 days" },
] as const;

type RangeKey = (typeof RANGES)[number]["key"];

function isRange(v: string | undefined): v is RangeKey {
  return v === "24h" || v === "7d" || v === "30d";
}

const VERDICT_COLORS: Record<string, string> = {
  approved: "#34d399",
  needs_revision: "#f59e0b",
  rejected: "#e11d48",
};

const STAGE_COLORS = [
  "#38bdf8",
  "#a78bfa",
  "#f59e0b",
  "#f472b6",
  "#34d399",
  "#22d3ee",
];

export default async function AnalyticsPage({
  searchParams,
}: {
  searchParams: Promise<{ range?: string }>;
}) {
  const sp = await searchParams;
  const range: RangeKey = isRange(sp.range) ? sp.range : "7d";

  let data: AnalyticsSnapshot | null = null;
  let error: string | null = null;
  try {
    data = await getAnalytics(range);
  } catch (e) {
    error = e instanceof Error ? e.message : String(e);
  }

  const verdictTotal = data?.reviewOutcome.reduce((a, v) => a + v.value, 0) ?? 0;
  const approved = data?.reviewOutcome.find((v) => v.label === "approved")?.value ?? 0;
  const passRate = verdictTotal ? Math.round((approved / verdictTotal) * 100) : null;

  return (
    <main className="space-y-7">
      <PageHeader
        eyebrow="Analytics"
        title="Newsroom intelligence"
        subtitle="Publishing velocity, editorial quality, sources, and model usage."
        right={
          <div className="flex rounded-lg border border-line bg-panel p-0.5">
            {RANGES.map((r) => (
              <Link
                key={r.key}
                href={`/analytics?range=${r.key}`}
                className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                  r.key === range
                    ? "bg-white text-ink"
                    : "text-neutral-400 hover:text-neutral-100"
                }`}
              >
                {r.label}
              </Link>
            ))}
          </div>
        }
      />

      {error ? (
        <div className="rounded-lg border border-accent/40 bg-accent/10 p-4 text-sm">
          <p className="font-semibold text-accent">Analytics unavailable</p>
          <p className="mt-1 break-words text-neutral-300">{error}</p>
        </div>
      ) : null}

      {data ? (
        <>
          <section className="grid grid-cols-2 gap-3 md:grid-cols-5">
            <KpiCard
              label="Published"
              value={String(data.totals.published)}
              hint="cards live on Telegram"
              tone="good"
            />
            <KpiCard
              label="In pipeline"
              value={String(data.totals.inPipeline)}
              hint="active stories"
            />
            <KpiCard
              label="Review pass rate"
              value={passRate === null ? "—" : `${passRate}%`}
              hint={`${verdictTotal} review${verdictTotal === 1 ? "" : "s"} total`}
              tone={passRate !== null && passRate < 50 ? "warn" : "good"}
            />
            <KpiCard
              label="Needs revision"
              value={String(data.totals.revisionCount)}
              hint="drafts waiting on a rewrite"
              tone={data.totals.revisionCount ? "warn" : "good"}
            />
            <KpiCard
              label="Median to publish"
              value={
                data.queueLatency.medianMinutes
                  ? `${Math.round(data.queueLatency.medianMinutes)}m`
                  : "—"
              }
              hint={`p95 ${data.queueLatency.p95Minutes}m`}
            />
          </section>

          <section className="grid gap-4 lg:grid-cols-2">
            <ChartCard
              title="Publishing velocity"
              hint="Cards published per day in the selected range"
            >
              {data.pubsOverTime.length === 0 ? (
                <EmptyState title="No cards published in this range." />
              ) : (
                <BarChart
                  data={data.pubsOverTime.map((p) => ({
                    label: p.date.slice(5),
                    values: [p.value],
                  }))}
                  series={[{ name: "Published", color: "#22d3ee" }]}
                />
              )}
            </ChartCard>

            <ChartCard title="Funnel" hint="Stories that reached each stage (all time)">
              <Funnel
                stages={data.funnel.map((f, i) => ({
                  label: f.label,
                  count: f.count,
                  color: STAGE_COLORS[i % STAGE_COLORS.length],
                }))}
              />
            </ChartCard>
          </section>

          <section className="grid gap-4 lg:grid-cols-2">
            <ChartCard title="Editorial review outcome" hint="Verdicts from the reviewer">
              {verdictTotal === 0 ? (
                <EmptyState title="No reviews yet." />
              ) : (
                <Donut
                  centerLabel="reviews"
                  centerValue={String(verdictTotal)}
                  segments={data.reviewOutcome.map((v) => ({
                    label: v.label.replaceAll("_", " "),
                    value: v.value,
                    color: VERDICT_COLORS[v.label] ?? "#64748b",
                  }))}
                />
              )}
            </ChartCard>

            <ChartCard title="Source mix" hint="Stories discovered per publisher">
              <HBar
                color="#38bdf8"
                items={data.sourceMix
                  .filter((s) => s.stories > 0)
                  .map((s) => ({
                    label: s.source,
                    value: s.stories,
                    hint: s.published ? `${s.published} pub` : undefined,
                  }))}
              />
            </ChartCard>
          </section>

          <section className="grid gap-4 lg:grid-cols-2">
            <ChartCard title="Model usage" hint="Calls per model from agent_runs">
              <HBar
                color={chartPalette[4]}
                items={data.models.map((m) => ({
                  label: m.model,
                  value: m.calls,
                  hint: `${m.latencyAvg} ms avg`,
                }))}
                empty="No model calls recorded."
              />
            </ChartCard>

            <ChartCard title="Category mix" hint="Stories by category">
              <HBar
                color={chartPalette[1]}
                items={data.categoryMix.map((c) => ({ label: c.category, value: c.count }))}
              />
            </ChartCard>
          </section>

          <section className="grid gap-4 lg:grid-cols-2">
            <ChartCard title="Relevance distribution" hint="Hindu-relevance score buckets">
              <HBar
                color="#a78bfa"
                items={data.relevanceBuckets.map((b) => ({ label: b.label, value: b.count }))}
              />
            </ChartCard>

            <ChartCard title="Agent Reach usage" hint="Daily calls against the free cap (20)">
              {data.reachUsage.length === 0 ? (
                <p className="py-6 text-center text-sm text-neutral-600">
                  0 calls in this range — within the 20/day free cap.
                </p>
              ) : (
                <BarChart
                  data={data.reachUsage.map((r) => ({ label: r.date.slice(5), values: [r.calls] }))}
                  series={[{ name: "Calls", color: "#f59e0b" }]}
                />
              )}
            </ChartCard>
          </section>
        </>
      ) : null}
    </main>
  );
}
