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
