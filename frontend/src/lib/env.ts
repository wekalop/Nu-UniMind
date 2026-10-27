/**
 * Public runtime configuration. The only place the web app reads environment variables.
 * NEXT_PUBLIC_* values are inlined at build time.
 */
export const env = {
  apiUrl: process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000",
  appEnv: process.env.NEXT_PUBLIC_APP_ENV ?? "development",
} as const;
