import { NextResponse } from "next/server";
import { getAnalytics, type AnalyticsSnapshot } from "@/lib/db";

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  const { searchParams } = new URL(request.url);
  const range = (searchParams.get("range") ?? "7d") as
    | "24h"
    | "7d"
    | "30d";
  if (!["24h", "7d", "30d"].includes(range)) {
    return NextResponse.json({ error: "bad range" }, { status: 400 });
  }
  let snapshot: AnalyticsSnapshot | null = null;
  let error: string | null = null;
  try {
    snapshot = await getAnalytics(range);
  } catch (e) {
    error = e instanceof Error ? e.message : String(e);
  }
  return NextResponse.json({ range, snapshot, error });
}
