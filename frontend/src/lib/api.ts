import { env } from "@/lib/env";
import { clearAccessToken, getAccessToken } from "@/lib/session";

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
 * Thin fetch wrapper for the UniMind API.
 * Handles authentication and API errors, returning the response for JSON or streaming.
 */
export async function apiRequest(
  path: string,
  init: RequestInit = {},
): Promise<Response> {
  const headers = new Headers(init.headers);

  if (!headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const token = getAccessToken();
  const isPublicAuthRoute = path.startsWith("/auth/");
  const usesSessionToken = Boolean(token && !isPublicAuthRoute);

  if (token && !isPublicAuthRoute) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${env.apiUrl}${path}`, {
    ...init,
    headers,
  });

  if (!response.ok) {
    if (
      response.status === 401 &&
      usesSessionToken &&
      getAccessToken() === token
    ) {
      clearAccessToken();

      if (typeof window !== "undefined") {
        window.location.replace("/");
      }
    }

    const body = await response.json().catch(() => null);

    throw new ApiError(
      response.status,
      body?.error?.code ?? "unknown_error",
      body?.error?.message ?? response.statusText,
      body?.error?.request_id ??
      response.headers.get("X-Request-ID") ??
      undefined,
    );
  }

  return response;
}

export async function apiFetch<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  return (await (await apiRequest(path, init)).json()) as T;
}
