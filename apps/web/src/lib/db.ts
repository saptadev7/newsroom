import { neon } from "@neondatabase/serverless";

/**
 * Neon over HTTP: works in a Cloudflare Worker (no TCP sockets) and locally.
 * Queries are parameterised; nothing here interpolates user input.
 */
export function db() {
  const url = process.env.DATABASE_URL;
  if (!url) throw new Error("DATABASE_URL is not set");
  return neon(url);
}

export type QueueHealth = {
  jobs: Record<string, number>;
  workers: { worker: string; lastSeen: string; note: string }[];
};

export async function queueHealth(): Promise<QueueHealth> {
  const sql = db();
  const jobs = (await sql`
    SELECT status, count(*)::int AS n FROM jobs GROUP BY status
  `) as { status: string; n: number }[];
  const workers = (await sql`
    SELECT worker, last_seen, note FROM heartbeat ORDER BY last_seen DESC LIMIT 5
  `) as { worker: string; last_seen: string; note: string }[];
  return {
    jobs: Object.fromEntries(jobs.map((r) => [r.status, r.n])),
    workers: workers.map((w) => ({
      worker: w.worker,
      lastSeen: new Date(w.last_seen).toISOString(),
      note: w.note,
    })),
  };
}

export type StoryRow = {
  id: string;
  title: string;
  canonicalUrl: string;
  status: string;
  category: string | null;
  priority: number;
  discoveredAt: string;
  sourceName: string | null;
  draftId: string | null;
  headline: string | null;
  imagePath: string | null;
};

export async function listStories(limit = 50): Promise<StoryRow[]> {
  const sql = db();
  const rows = (await sql`
    SELECT s.id, s.title, s.canonical_url, s.status, s.category, s.priority,
           s.discovered_at, src.name AS source_name,
           d.id AS draft_id, d.headline,
           (SELECT g.public_url FROM generated_images g
             WHERE g.draft_id = d.id AND g.status = 'passed'
             ORDER BY g.page_no LIMIT 1) AS image_path
    FROM stories s
    LEFT JOIN sources src ON src.id = s.source_id
    LEFT JOIN LATERAL (
      SELECT id, headline FROM content_drafts
      WHERE story_id = s.id ORDER BY version DESC LIMIT 1
    ) d ON true
    WHERE s.merged_into IS NULL
    ORDER BY s.discovered_at DESC
    LIMIT ${limit}
  `) as Record<string, unknown>[];
  return rows.map((r) => ({
    id: String(r.id),
    title: String(r.title),
    canonicalUrl: String(r.canonical_url),
    status: String(r.status),
    category: (r.category as string) ?? null,
    priority: Number(r.priority ?? 0),
    discoveredAt: new Date(r.discovered_at as string).toISOString(),
    sourceName: (r.source_name as string) ?? null,
    draftId: (r.draft_id as string) ?? null,
    headline: (r.headline as string) ?? null,
    imagePath: (r.image_path as string) ?? null,
  }));
}

export async function counts(): Promise<Record<string, number>> {
  const sql = db();
  const rows = (await sql`
    SELECT status, count(*)::int AS n FROM stories WHERE merged_into IS NULL GROUP BY status
  `) as { status: string; n: number }[];
  return Object.fromEntries(rows.map((r) => [r.status, r.n]));
}


export type JobRow = {
  id: string;
  kind: string;
  status: string;
  attempts: number;
  maxAttempts: number;
  lockedBy: string | null;
  lockedAt: string | null;
  lastError: string | null;
  runAfter: string;
  createdAt: string;
};

export type StuckStory = {
  id: string;
  status: string;
  title: string;
  jobKind: string | null;
  jobStatus: string | null;
};

export type DraftReview = {
  id: string;
  version: number;
  status: string;
  headline: string | null;
  verdict: string | null;
  feedback: string[];
  checks: Record<string, unknown>;
  reviewedAt: string | null;
};

export type Publication = {
  storyId: string;
  title: string;
  mediaId: string;
  provider: string;
  publishedAt: string;
};

export type HealthIssue = {
  kind: string;
  message: string;
};

export type PipelineHealth = {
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
  workers: { worker: string; lastSeen: string; note: string }[];
  staleWorkers: { worker: string; lastSeen: string; note: string }[];
};

type RawCount = { status: string; n: number };
type RawJob = {
  id: string;
  kind: string;
  status: string;
  attempts: number;
  max_attempts: number;
  locked_by: string | null;
  locked_at: string | null;
  last_error: string | null;
  run_after: string;
  created_at: string;
};
type RawStuck = {
  id: string;
  status: string;
  title: string;
  jobkind: string | null;
  jobstatus: string | null;
};
type RawDraft = {
  id: string;
  version: number;
  status: string;
  headline: string | null;
  verdict: string | null;
  feedback: unknown;
  checks: unknown;
  reviewed_at: string | null;
};
type RawPub = {
  story_id: string;
  title: string;
  media_id: string;
  provider: string;
  published_at: string;
};
type RawWorker = { worker: string; last_seen: string; note: string | null };

type AnyRow = Record<string, unknown>;

function str(r: AnyRow, k: string): string | null {
  const v = r[k];
  return v == null ? null : String(v);
}
function num(r: AnyRow, k: string): number {
  return Number(r[k] ?? 0);
}

export async function pipelineHealth(): Promise<PipelineHealth> {
  const sql = db();
  const now = new Date();

  const [
    jobsByStatusRows,
    jobsByKindRows,
    dueRows,
    runningRows,
    deadRows,
    storyStatusRows,
    stuckRows,
    draftRows,
    pubRows,
    workerRows,
  ] = await Promise.all([
    sql`SELECT status, count(*)::int AS n FROM jobs GROUP BY status` as unknown as RawCount[],
    sql`SELECT kind, status, count(*)::int AS n FROM jobs GROUP BY kind, status ORDER BY kind, status`,
    sql`SELECT kind, count(*)::int AS n FROM jobs WHERE status = 'pending' AND run_after <= now() GROUP BY kind`,
    sql`SELECT id, kind, status, attempts::int AS attempts, max_attempts::int AS maxAttempts,
             locked_by AS "lockedBy", locked_at AS "lockedAt", last_error AS "lastError",
             run_after AS "runAfter", created_at AS "createdAt"
        FROM jobs WHERE status = 'running' ORDER BY locked_at ASC NULLS LAST LIMIT 10`,
    sql`SELECT kind, last_error AS "lastError", updated_at AS "updatedAt"
        FROM jobs WHERE status = 'dead' ORDER BY updated_at DESC LIMIT 8`,
    sql`SELECT status, count(*)::int AS n FROM stories WHERE merged_into IS NULL GROUP BY status`,
    sql`SELECT s.id, s.status, s.title,
             j.kind AS "jobKind", j.status AS "jobStatus"
        FROM stories s
        LEFT JOIN jobs j ON j.payload->>'story_id' = s.id::text AND j.status IN ('pending','running')
        WHERE s.status IN ('researching','writing_pending','editorial_review','revision_required')
          AND j.id IS NULL
        ORDER BY s.updated_at DESC LIMIT 10`,
    sql`SELECT d.id, d.version::int AS version, d.status, d.headline,
             r.verdict, r.feedback, r.checks, r.created_at AS "reviewedAt"
        FROM content_drafts d
        LEFT JOIN LATERAL (
          SELECT * FROM editorial_reviews er
          WHERE er.draft_id = d.id ORDER BY er.created_at DESC LIMIT 1
        ) r ON true
        ORDER BY d.created_at DESC LIMIT 10`,
    sql`SELECT p.story_id AS "storyId", s.title, p.media_id AS "mediaId", p.provider,
             p.published_at AS "publishedAt"
        FROM publications p
        JOIN stories s ON s.id = p.story_id
        WHERE p.status = 'published'
        ORDER BY p.published_at DESC LIMIT 5`,
    sql`SELECT worker, last_seen AS "lastSeen", note FROM heartbeat ORDER BY last_seen DESC LIMIT 5`,
  ]);

  const jobsByStatus: Record<string, number> = {};
  for (const r of jobsByStatusRows as Record<string, unknown>[]) {
    jobsByStatus[String(r.status)] = Number(r.n);
  }

  const jobsByKind: Record<string, Record<string, number>> = {};
  for (const r of jobsByKindRows as Record<string, unknown>[]) {
    const k = String(r.kind);
    const st = String(r.status);
    if (!jobsByKind[k]) jobsByKind[k] = {};
    jobsByKind[k][st] = Number(r.n);
  }

  const dueNow: Record<string, number> = {};
  for (const r of dueRows as unknown as AnyRow[]) {
    dueNow[str(r, "kind") ?? ""] = num(r, "n");
  }

  const toJob = (r: AnyRow): JobRow => ({
    id: str(r, "id") ?? "",
    kind: str(r, "kind") ?? "",
    status: str(r, "status") ?? "",
    attempts: num(r, "attempts"),
    maxAttempts: num(r, "maxAttempts"),
    lockedBy: str(r, "lockedBy"),
    lockedAt: str(r, "lockedAt") ? new Date(str(r, "lockedAt")!).toISOString() : null,
    lastError: str(r, "lastError"),
    runAfter: new Date(str(r, "runAfter")!).toISOString(),
    createdAt: new Date(str(r, "createdAt")!).toISOString(),
  });

  const running = (runningRows as unknown as AnyRow[]).map(toJob);
  const fifteenMinAgo = new Date(now.getTime() - 15 * 60 * 1000);
  const staleRunning = running.filter((j) =>
    j.lockedAt && new Date(j.lockedAt) < fifteenMinAgo
  );

  const dead = (deadRows as unknown as AnyRow[]).map((r) => ({
    kind: str(r, "kind") ?? "",
    lastError: str(r, "lastError"),
    updatedAt: new Date(str(r, "updatedAt")!).toISOString(),
  }));

  const storiesByStatus: Record<string, number> = {};
  for (const r of storyStatusRows as unknown as AnyRow[]) {
    storiesByStatus[str(r, "status") ?? ""] = num(r, "n");
  }

  const stuck: StuckStory[] = (stuckRows as unknown as AnyRow[]).map((r) => ({
    id: str(r, "id") ?? "", status: str(r, "status") ?? "", title: str(r, "title") ?? "",
    jobKind: str(r, "jobKind"), jobStatus: str(r, "jobStatus"),
  }));

  const drafts: DraftReview[] = (draftRows as unknown as AnyRow[]).map((r) => {
    let feedback = r.feedback;
    if (typeof feedback === "string") {
      try { feedback = JSON.parse(feedback); } catch { feedback = []; }
    }
    let checks = r.checks;
    if (typeof checks === "string") {
      try { checks = JSON.parse(checks); } catch { checks = {}; }
    }
    const reviewedAtRaw = str(r, "reviewedAt");
    return {
      id: str(r, "id") ?? "", version: num(r, "version"), status: str(r, "status") ?? "",
      headline: str(r, "headline"), verdict: str(r, "verdict"),
      feedback: Array.isArray(feedback) ? feedback.map(String) : [],
      checks: checks && typeof checks === "object" ? (checks as Record<string, unknown>) : {},
      reviewedAt: reviewedAtRaw ? new Date(reviewedAtRaw).toISOString() : null,
    };
  });

  const publications: Publication[] = (pubRows as unknown as AnyRow[]).map((r) => ({
    storyId: str(r, "storyId") ?? "", title: str(r, "title") ?? "", mediaId: str(r, "mediaId") ?? "",
    provider: str(r, "provider") ?? "", publishedAt: new Date(str(r, "publishedAt")!).toISOString(),
  }));

  const workers = (workerRows as unknown as AnyRow[]).map((w) => ({
    worker: str(w, "worker") ?? "",
    lastSeen: new Date(str(w, "lastSeen")!).toISOString(),
    note: str(w, "note") ?? "",
  }));

  const fifteenMinAgoMs = now.getTime() - 15 * 60 * 1000;
  const staleWorkers = workers.filter((w) =>
    new Date(w.lastSeen).getTime() < fifteenMinAgoMs
  );

  // Tick window: 03:30-17:30 UTC, every 30 min.
  const utc = now.getUTCHours() * 60 + now.getUTCMinutes();
  const tickWindowOpen = utc >= 3 * 60 + 30 && utc <= 17 * 60 + 30;
  const nextMinute = Math.ceil(utc / 30) * 30;
  const nextTick = nextMinute <= utc ? new Date(now.getTime() + (30 - (utc % 30)) * 60000)
    : new Date(now.getTime() + (nextMinute - utc) * 60000);

  const issues: HealthIssue[] = [];
  if (staleWorkers.length) issues.push({ kind: "stale_workers", message: `${staleWorkers.length} stale worker heartbeat(s)` });
  if (staleRunning.length) issues.push({ kind: "stale_jobs", message: `${staleRunning.length} job(s) running >15m (dead lease)` });
  if (dead.length) issues.push({ kind: "dead_jobs", message: `${dead.length} dead job(s)` });
  if (stuck.length) issues.push({ kind: "stuck_stories", message: `${stuck.length} story(ies) stuck with no live job` });
  const failedDrafts = drafts.filter((d) => d.verdict === "needs_revision" || d.verdict === "rejected");
  if (failedDrafts.length) issues.push({ kind: "failed_drafts", message: `${failedDrafts.length} draft(s) failed review/gate` });
  const lastPub = publications[0]?.publishedAt;
  if (lastPub) {
    const pubAgeMin = (now.getTime() - new Date(lastPub).getTime()) / 60000;
    if (pubAgeMin > 180) issues.push({ kind: "no_recent_card", message: `no card published in ${Math.round(pubAgeMin)} min` });
  }

  return {
    ok: issues.length === 0,
    issues,
    now: now.toISOString(),
    tickWindowOpen,
    nextTick: nextTick.toISOString(),
    jobsByStatus,
    jobsByKind,
    dueNow,
    running,
    staleRunning,
    dead,
    storiesByStatus,
    stuck,
    drafts,
    publications,
    lastPublished: lastPub ?? null,
    workers,
    staleWorkers,
  };
}

export type StoryDetail = {
  story: StoryRow;
  draft: { id: string; version: number; headline: string; dek: string | null; body: string[]; status: string } | null;
  review: { verdict: string; feedback: string[]; checks: Record<string, unknown> } | null;
  imageUrl: string | null;
  publication: { mediaId: string; provider: string; publishedAt: string } | null;
  relevance: number;
  stance: string[];
};

export async function getStoryDetail(id: string): Promise<StoryDetail | null> {
  const sql = db();
  const rows = (await sql`
    SELECT s.id, s.title, s.canonical_url, s.status, s.category, s.priority,
           s.discovered_at, s.relevance_score, s.stance_matches, src.name AS source_name,
           d.id AS draft_id, d.headline, d.dek, d.body_paragraphs, d.version, d.status AS draft_status,
           g.path AS image_path, g.public_url AS image_url
    FROM stories s
    LEFT JOIN sources src ON src.id = s.source_id
    LEFT JOIN LATERAL (
      SELECT id, headline, dek, body_paragraphs, version, status FROM content_drafts
      WHERE story_id = s.id ORDER BY version DESC LIMIT 1
    ) d ON true
    LEFT JOIN LATERAL (
      SELECT path, public_url FROM generated_images WHERE draft_id = d.id
      ORDER BY created_at DESC LIMIT 1
    ) g ON true
    WHERE s.id = ${id}::uuid
  `) as Record<string, unknown>[];
  if (!rows[0]) return null;
  const r = rows[0];
  const story: StoryRow = {
    id: String(r.id), title: String(r.title), canonicalUrl: String(r.canonical_url),
    status: String(r.status), category: (r.category as string) ?? null,
    priority: Number(r.priority ?? 0), discoveredAt: new Date(r.discovered_at as string).toISOString(),
    sourceName: (r.source_name as string) ?? null,
    draftId: (r.draft_id as string) ?? null, headline: (r.headline as string) ?? null,
    imagePath: (r.image_path as string) ?? null,
  };
  let draft: StoryDetail["draft"] = null;
  if (r.draft_id) {
    let body = r.body_paragraphs as unknown;
    if (typeof body === "string") try { body = JSON.parse(body); } catch { body = []; }
    draft = { id: String(r.draft_id), version: Number(r.version ?? 1), headline: String(r.headline ?? ""),
      dek: (r.dek as string) ?? null, body: Array.isArray(body) ? body.map(String) : [],
      status: String(r.draft_status ?? "draft") };
  }
  let review: StoryDetail["review"] = null;
  if (r.draft_id) {
    const rev = (await sql`SELECT verdict, feedback, checks FROM editorial_reviews WHERE draft_id = ${String(r.draft_id)}::uuid ORDER BY created_at DESC LIMIT 1`) as Record<string, unknown>[];
    if (rev[0]) {
      let feedback = rev[0].feedback as unknown;
      if (typeof feedback === "string") try { feedback = JSON.parse(feedback); } catch { feedback = []; }
      let checks = rev[0].checks as unknown;
      if (typeof checks === "string") try { checks = JSON.parse(checks); } catch { checks = {}; }
      review = { verdict: String(rev[0].verdict), feedback: Array.isArray(feedback)?feedback.map(String):[], checks: (checks && typeof checks==='object') ? checks as Record<string,unknown> : {} };
    }
  }
  let publication: StoryDetail["publication"] = null;
  if (r.draft_id) {
    const pub = (await sql`SELECT media_id AS "mediaId", provider, published_at AS "publishedAt" FROM publications WHERE draft_id = ${String(r.draft_id)}::uuid ORDER BY published_at DESC LIMIT 1`) as Record<string, unknown>[];
    if (pub[0]) {
      publication = { mediaId: str(pub[0], "mediaId") ?? "", provider: str(pub[0], "provider") ?? "", publishedAt: str(pub[0], "publishedAt") ? new Date(str(pub[0], "publishedAt")!).toISOString() : "" };
    }
  }
  const stanceRaw = str(r, "stance_matches") ?? "";
  const stance = stanceRaw ? stanceRaw.split(",").filter(Boolean) : [];
  const relevanceRaw = r.relevance_score ?? 0;
  const relevance = typeof relevanceRaw === "number" ? relevanceRaw : Number(relevanceRaw ?? 0) || 0;
  let imageUrl: StoryDetail["imageUrl"] = null;
  if (r.image_url) imageUrl = String(r.image_url);

  return { story, draft, review, publication, imageUrl, relevance, stance };
}

/* ------------------------------------------------------------- analytics */

export type TimeBucket = { date: string; value: number };
export type FunnelStage = { label: string; count: number };
export type SourceStat = { source: string; stories: number; published: number };
export type ModelStat = { model: string; calls: number; ok: number; failed: number; latencyAvg: number };
export type ReachUsage = { date: string; calls: number };

export type AnalyticsSnapshot = {
  range: "24h" | "7d" | "30d";
  totals: {
    discovered: number;
    published: number;
    inPipeline: number;
    awaitingApproval: number;
    revisionCount: number;
  };
  pubsOverTime: TimeBucket[];
  funnel: FunnelStage[];
  reviewOutcome: { label: string; value: number }[];
  sourceMix: SourceStat[];
  models: ModelStat[];
  queueLatency: { medianMinutes: number; p95Minutes: number };
  categoryMix: { category: string; count: number }[];
  relevanceBuckets: { label: string; count: number }[];
  reachUsage: ReachUsage[];
};

function pctNum(part: number, total: number): number {
  if (!total) return 0;
  return Math.round((part / total) * 100);
}

function whereRange(range: string): string {
  const days = range === "24h" ? 1 : range === "30d" ? 30 : 7;
  return new Date(Date.now() - days * 24 * 60 * 60 * 1000).toISOString();
}

export async function getAnalytics(range: "24h" | "7d" | "30d" = "7d"): Promise<AnalyticsSnapshot> {
  const sql = db();
  const since = whereRange(range);

  const [
    storyStatusRows,
    pubRows,
    reviewRows,
    sourceRows,
    modelRows,
    reachRows,
    categoryRows,
    relevanceRows,
    funnelReachRows,
    latencyRows,
  ] = await Promise.all([
    sql`SELECT status, count(*)::int AS n FROM stories WHERE merged_into IS NULL GROUP BY status`,
    sql`SELECT date_trunc('day', published_at)::date AS date, count(*)::int AS n
         FROM publications WHERE status='published' AND published_at >= ${since} GROUP BY 1 ORDER BY 1`,
    sql`SELECT verdict, count(*)::int AS n FROM editorial_reviews GROUP BY verdict`,
    sql`SELECT src.name AS source, count(s.id)::int AS stories,
             sum(CASE WHEN p.status='published' THEN 1 ELSE 0 END)::int AS published
         FROM sources src
         LEFT JOIN stories s ON s.source_id = src.id AND s.merged_into IS NULL
         LEFT JOIN publications p ON p.story_id = s.id AND p.status='published'
         GROUP BY src.name ORDER BY stories DESC NULLS LAST LIMIT 12`,
    sql`SELECT model,
             count(*)::int AS calls,
             sum(CASE WHEN status='ok' THEN 1 ELSE 0 END)::int AS ok,
             sum(CASE WHEN status IN ('failed','skipped') THEN 1 ELSE 0 END)::int AS failed,
             round(avg(latency_ms))::int AS latency_avg
         FROM agent_runs GROUP BY model ORDER BY calls DESC LIMIT 12`,
    sql`SELECT date_trunc('day', created_at)::date AS date, count(*)::int AS calls
         FROM agent_reach_usage WHERE created_at >= ${since} GROUP BY 1 ORDER BY 1`,
    sql`SELECT category, count(*)::int AS n FROM stories WHERE merged_into IS NULL AND category IS NOT NULL GROUP BY category ORDER BY n DESC LIMIT 10`,
    sql`SELECT CASE WHEN relevance_score >= 0.8 THEN 'High (0.8-1.0)'
                   WHEN relevance_score >= 0.5 THEN 'Med (0.5-0.79)'
                   ELSE 'Low (<0.5)' END AS bucket, count(*)::int AS n
         FROM stories WHERE merged_into IS NULL GROUP BY 1`,
    sql`SELECT
             (SELECT count(*) FROM stories WHERE merged_into IS NULL) AS discovered,
             (SELECT count(*) FROM research_reports) AS researched,
             (SELECT count(*) FROM content_drafts) AS drafted,
             (SELECT count(*) FROM editorial_reviews) AS reviewed,
             (SELECT count(*) FROM generated_images) AS rendered,
             (SELECT count(*) FROM publications WHERE status='published') AS published`,
    sql`SELECT
             COALESCE(percentile_cont(0.5) WITHIN GROUP (
               ORDER BY EXTRACT(EPOCH FROM (p.published_at - s.discovered_at)) / 60
             )::float, 0) AS median,
             COALESCE(percentile_cont(0.95) WITHIN GROUP (
               ORDER BY EXTRACT(EPOCH FROM (p.published_at - s.discovered_at)) / 60
             )::float, 0) AS p95
         FROM publications p JOIN stories s ON s.id = p.story_id
         WHERE p.status='published'`,
  ]);

  const totals: Record<string, number> = {};
  for (const r of storyStatusRows as Record<string, unknown>[]) {
    totals[String(r.status)] = Number(r.n);
  }
  const inPipeline = Object.entries(totals).reduce((sum, [k, v]) => {
    if (k === "archived" || k === "published" || k === "rejected") return sum;
    return sum + v;
  }, 0);

  return {
    range,
    totals: {
      discovered: totals.discovered ?? 0,
      published: totals.published ?? 0,
      inPipeline,
      awaitingApproval: totals.awaiting_approval ?? 0,
      revisionCount: totals.revision_required ?? 0,
    },
    pubsOverTime: (pubRows as unknown as AnyRow[]).map((r) => ({
      date: String(r.date),
      value: num(r, "n"),
    })),
    funnel: (() => {
      const f = (funnelReachRows as unknown as AnyRow[])[0];
      const discovered = num(f, "discovered") || 1;
      return [
        { label: "Discovered", count: num(f, "discovered"), pct: 100 },
        { label: "Researched", count: num(f, "researched"), pct: pctNum(num(f, "researched"), discovered) },
        { label: "Drafted", count: num(f, "drafted"), pct: pctNum(num(f, "drafted"), discovered) },
        { label: "Reviewed", count: num(f, "reviewed"), pct: pctNum(num(f, "reviewed"), discovered) },
        { label: "Rendered", count: num(f, "rendered"), pct: pctNum(num(f, "rendered"), discovered) },
        { label: "Published", count: num(f, "published"), pct: pctNum(num(f, "published"), discovered) },
      ];
    })(),
    reviewOutcome: (reviewRows as Record<string, unknown>[]).map((r) => ({
      label: String(r.verdict ?? "â€”"),
      value: Number(r.n),
    })),
    sourceMix: (sourceRows as unknown as AnyRow[]).map((r) => ({
      source: str(r, "source") ?? "â€”",
      stories: num(r, "stories"),
      published: num(r, "published"),
    })),
    models: (modelRows as unknown as AnyRow[]).map((r) => ({
      model: str(r, "model") ?? "â€”",
      calls: num(r, "calls"),
      ok: num(r, "ok"),
      failed: num(r, "failed"),
      latencyAvg: num(r, "latency_avg"),
    })),
    queueLatency: {
      medianMinutes: Math.round(num((latencyRows as unknown as AnyRow[])[0], "median")),
      p95Minutes: Math.round(num((latencyRows as unknown as AnyRow[])[0], "p95")),
    },
    categoryMix: (categoryRows as unknown as AnyRow[]).map((r) => ({
      category: str(r, "category") ?? "â€”",
      count: num(r, "n"),
    })),
    relevanceBuckets: (relevanceRows as unknown as AnyRow[]).map((r) => ({
      label: str(r, "bucket") ?? "â€”",
      count: num(r, "n"),
    })),
    reachUsage: (reachRows as unknown as AnyRow[]).map((r) => ({
      date: String(r.date),
      calls: num(r, "calls"),
    })),
  };
}

export const STORY_GROUPS: Record<string, string[]> = {
  live: [
    "discovered",
    "research_pending",
    "researching",
    "verification_pending",
    "verified",
    "verification_failed",
    "analysis_pending",
    "writing_pending",
    "draft_generated",
    "editorial_review",
    "revision_required",
    "design_pending",
    "image_generated",
    "quality_check_failed",
    "awaiting_approval",
    "approved",
    "publishing",
    "publication_failed",
  ],
  review: ["editorial_review", "revision_required", "awaiting_approval"],
  rendered: ["design_pending", "image_generated", "approved", "publishing"],
  published: ["published"],
  closed: ["rejected", "archived", "verification_failed", "publication_failed"],
};

export type StoryPageResult = {
  rows: StoryRow[];
  total: number;
  limit: number;
  offset: number;
};

export async function listStoriesFiltered(opts: {
  group?: string;
  q?: string;
  limit?: number;
  offset?: number;
}): Promise<StoryPageResult> {
  const sql = db();
  const limit = Math.min(Math.max(opts.limit ?? 24, 1), 100);
  const offset = Math.max(opts.offset ?? 0, 0);
  const group = opts.group && opts.group !== "all" ? opts.group : "";
  const q = (opts.q ?? "").trim();
  const statuses = group ? STORY_GROUPS[group] ?? [] : [];
  const hasStatuses = statuses.length > 0;

  const rows = hasStatuses
    ? ((await sql`
        SELECT s.id, s.title, s.canonical_url, s.status, s.category, s.priority,
               s.discovered_at, src.name AS source_name,
               d.id AS draft_id, d.headline,
               (SELECT g.public_url FROM generated_images g
                 WHERE g.draft_id = d.id AND g.status = 'passed'
                 ORDER BY g.page_no LIMIT 1) AS image_path
        FROM stories s
        LEFT JOIN sources src ON src.id = s.source_id
        LEFT JOIN LATERAL (
          SELECT id, headline FROM content_drafts
          WHERE story_id = s.id ORDER BY version DESC LIMIT 1
        ) d ON true
        WHERE s.merged_into IS NULL
          AND s.status = ANY(${statuses})
          AND (${q}::text = '' OR s.title ILIKE '%' || ${q} || '%' OR d.headline ILIKE '%' || ${q} || '%')
        ORDER BY s.discovered_at DESC
        LIMIT ${limit} OFFSET ${offset}
      `) as Record<string, unknown>[])
    : ((await sql`
        SELECT s.id, s.title, s.canonical_url, s.status, s.category, s.priority,
               s.discovered_at, src.name AS source_name,
               d.id AS draft_id, d.headline,
               (SELECT g.public_url FROM generated_images g
                 WHERE g.draft_id = d.id AND g.status = 'passed'
                 ORDER BY g.page_no LIMIT 1) AS image_path
        FROM stories s
        LEFT JOIN sources src ON src.id = s.source_id
        LEFT JOIN LATERAL (
          SELECT id, headline FROM content_drafts
          WHERE story_id = s.id ORDER BY version DESC LIMIT 1
        ) d ON true
        WHERE s.merged_into IS NULL
          AND (${q}::text = '' OR s.title ILIKE '%' || ${q} || '%' OR d.headline ILIKE '%' || ${q} || '%')
        ORDER BY s.discovered_at DESC
        LIMIT ${limit} OFFSET ${offset}
      `) as Record<string, unknown>[]);

  const countRows = hasStatuses
    ? ((await sql`
        SELECT count(*)::int AS n FROM stories s
        LEFT JOIN LATERAL (
          SELECT headline FROM content_drafts WHERE story_id = s.id ORDER BY version DESC LIMIT 1
        ) d ON true
        WHERE s.merged_into IS NULL AND s.status = ANY(${statuses})
          AND (${q}::text = '' OR s.title ILIKE '%' || ${q} || '%' OR d.headline ILIKE '%' || ${q} || '%')
      `) as Record<string, unknown>[])
    : ((await sql`
        SELECT count(*)::int AS n FROM stories s
        LEFT JOIN LATERAL (
          SELECT headline FROM content_drafts WHERE story_id = s.id ORDER BY version DESC LIMIT 1
        ) d ON true
        WHERE s.merged_into IS NULL
          AND (${q}::text = '' OR s.title ILIKE '%' || ${q} || '%' OR d.headline ILIKE '%' || ${q} || '%')
      `) as Record<string, unknown>[]);

  return {
    rows: rows.map((r) => ({
      id: String(r.id),
      title: String(r.title),
      canonicalUrl: String(r.canonical_url),
      status: String(r.status),
      category: (r.category as string) ?? null,
      priority: Number(r.priority ?? 0),
      discoveredAt: new Date(r.discovered_at as string).toISOString(),
      sourceName: (r.source_name as string) ?? null,
      draftId: (r.draft_id as string) ?? null,
      headline: (r.headline as string) ?? null,
      imagePath: (r.image_path as string) ?? null,
    })),
    total: Number((countRows as unknown as AnyRow[])[0]?.n ?? 0),
    limit,
    offset,
  };
}
