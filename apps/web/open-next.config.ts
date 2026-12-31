import { defineCloudflareConfig } from "@opennextjs/cloudflare";

// OpenNext configuration. Minimal on purpose: the only special handling the
// dashboard needs is the Neon HTTP driver, which works in the Worker runtime.
export default defineCloudflareConfig({});
