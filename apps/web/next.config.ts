import type { NextConfig } from "next";

const config: NextConfig = {
  // The dashboard is the only consumer; keep the surface small.
  poweredByHeader: false,
  reactStrictMode: true,
};

export default config;
