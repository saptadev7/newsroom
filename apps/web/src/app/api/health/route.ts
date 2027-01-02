import { pipelineHealth } from "@/lib/db";

export const dynamic = "force-dynamic";

export async function GET() {
  const health = await pipelineHealth();
  return Response.json(health, {
    headers: { "cache-control": "no-store" },
  });
}
