/**
 * Newsroom scheduler.
 *
 * GitHub's scheduled workflows are best-effort and had stopped firing. This
 * Worker holds an explicit cron and calls the workflow_dispatch API instead,
 * so the tick runs whether or not the Windows machine is awake.
 *
 * Free tier: one dispatch every 30 min inside the newsroom window.
 */

const OWNER = "saptadev7";
const REPO = "newsroom";
const WORKFLOW = "tick.yml";
const REF = "master";

async function dispatch(env) {
  const response = await fetch(
    `https://api.github.com/repos/${OWNER}/${REPO}/actions/workflows/${WORKFLOW}/dispatches`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${env.GH_TOKEN}`,
        Accept: "application/vnd.github+json",
        "Content-Type": "application/json",
        "User-Agent": "newsroom-scheduler",
      },
      body: JSON.stringify({ ref: REF }),
    },
  );
  if (!response.ok) {
    console.error("dispatch failed", response.status, await response.text());
    return false;
  }
  return true;
}

export default {
  async scheduled(_controller, env, ctx) {
    ctx.waitUntil(dispatch(env));
  },

  // Manual trigger for testing: GET / returns the dispatch result.
  async fetch(_request, env, _ctx) {
    const ok = await dispatch(env);
    return new Response(JSON.stringify({ dispatched: ok }), {
      headers: { "Content-Type": "application/json" },
      status: ok ? 200 : 502,
    });
  },
};
