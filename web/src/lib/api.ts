import { env } from "@/lib/env";

/** Error body returned by every API failure: {"error": {code, message, request_id}}. */
export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message: string,
    public readonly requestId?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/**
 * Thin fetch wrapper for the UniMind API. Feature code calls this instead of `fetch`,
 * so the base URL, JSON handling and error format live in one place.
 * Quote `requestId` when reporting a bug: it matches the API log lines.
 */
export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${env.apiUrl}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init.headers },
  });

  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new ApiError(
      response.status,
      body?.error?.code ?? "unknown_error",
      body?.error?.message ?? response.statusText,
      body?.error?.request_id ?? response.headers.get("X-Request-ID") ?? undefined,
    );
  }

  return (await response.json()) as T;
}
