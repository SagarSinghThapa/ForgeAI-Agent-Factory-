import type { NextConfig } from "next";

/**
 * Runtime proxying from `/api/*` to `process.env.BACKEND_INTERNAL_URL` is handled
 * dynamically by `src/app/api/[...path]/route.ts` so container/Render env vars
 * do not get frozen into static build-time rewrites.
 */
const nextConfig: NextConfig = {
  reactStrictMode: true,
  output: "standalone",
};

export default nextConfig;
