import { NextResponse } from "next/server";
import { db } from "@/lib/db";

/**
 * The only write path a human has into the pipeline.
 *
 * Approving moves a story to 'approved', which is what lets the design and
 * publish jobs pick it up. Rejecting is final for that story. Both are recorded
 * in `approvals` so the decision is auditable after the fact.
 */
export async function POST(request: Request) {
  let body: { storyId?: string; decision?: string; note?: string };
  try {
    body = (await request.json()) as typeof body;
  } catch {
    return NextResponse.json({ error: "bad request" }, { status: 400 });
  }

  const { storyId, decision, note } = body;
  if (!storyId || (decision !== "approved" && decision !== "rejected")) {
    return NextResponse.json({ error: "storyId and decision are required" }, { status: 400 });
  }

  const sql = db();
  const rows = (await sql`
    SELECT s.id, s.status, d.id AS draft_id
    FROM stories s
    LEFT JOIN LATERAL (
      SELECT id FROM content_drafts WHERE story_id = s.id ORDER BY version DESC LIMIT 1
    ) d ON true
    WHERE s.id = ${storyId}::uuid AND s.merged_into IS NULL
  `) as { id: string; status: string; draft_id: string | null }[];

  const story = rows[0];
  if (!story) return NextResponse.json({ error: "story not found" }, { status: 404 });

  // Only a story that is genuinely waiting for a human can be decided. This
  // stops a stale tab from publishing something that already moved on.
  if (story.status !== "awaiting_approval") {
    return NextResponse.json(
      { error: `story is '${story.status}', not awaiting_approval` },
      { status: 409 },
    );
  }

  await sql`
    INSERT INTO approvals (story_id, draft_id, decision, decided_by, note)
    VALUES (${storyId}::uuid, ${story.draft_id}::uuid, ${decision}, 'dashboard', ${note ?? null})
  `;
  await sql`
    UPDATE stories SET status = ${decision === "approved" ? "approved" : "rejected"}
    WHERE id = ${storyId}::uuid
  `;

  return NextResponse.json({ ok: true, status: decision });
}
