import { counts, listStories, queueHealth } from "@/lib/db";
import DashboardClient from "@/components/dashboard-client";

export const dynamic = "force-dynamic";

const STATS: { key: string; label: string }[] = [
  { key: "awaiting_approval", label: "Awaiting you" },
  { key: "verified", label: "Verified" },
  { key: "draft_generated", label: "Drafted" },
  { key: "revision_required", label: "Needs revision" },
  { key: "image_generated", label: "Rendered" },
  { key: "published", label: "Published" },
  { key: "rejected", label: "Rejected" },
];

export default async function DashboardPage() {
  let storyCounts: Record<string, number> = {};
  let stories: Awaited<ReturnType<typeof listStories>> = [];
  let health: Awaited<ReturnType<typeof queueHealth>> | null = null;
  let failure: string | null = null;

  try {
    [storyCounts, stories, health] = await Promise.all([
      counts(),
      listStories(60),
      queueHealth(),
    ]);
  } catch (error) {
    failure = error instanceof Error ? error.message : String(error);
  }

  return (
    <DashboardClient
      storyCounts={storyCounts}
      stories={stories}
      health={health}
      failure={failure}
    />
  );
}
