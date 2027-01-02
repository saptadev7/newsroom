export const dynamic = "force-dynamic";

import { pipelineHealth, type PipelineHealth } from "@/lib/db";
import MonitorClient from "./monitor-client";

export default async function MonitorPage() {
  let health: PipelineHealth | null;
  let error: string | null = null;
  try {
    health = await pipelineHealth();
  } catch (e) {
    health = null;
    error = e instanceof Error ? e.message : String(e);
  }
  return <MonitorClient initialHealth={health} error={error} />;
}
