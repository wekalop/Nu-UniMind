import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  experimental: {
    // Keep `next dev` upgrade guidance on the security policy.
    agentUpgrade: "security",
  },
  // Self-contained server bundle for the production Docker image.
  output: "standalone",
  reactStrictMode: true,
  // Let the dev server load its scripts when the site is opened at 127.0.0.1 instead of
  // localhost (needed on machines where localhost does not reach Docker). Dev only.
  allowedDevOrigins: ["127.0.0.1"],
};

export default nextConfig;
