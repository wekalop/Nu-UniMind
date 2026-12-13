import { ApiError } from "@/lib/api";
import type { components } from "@/lib/api-schema";
import { env } from "@/lib/env";

// Types below are generated from docs/openapi.json. Do not edit them by hand.

export type AdminStudent = components["schemas"]["AdminStudent"];
export type NewStudent = components["schemas"]["NewStudent"];
type LoginResponse = components["schemas"]["LoginResponse"];

// The admin token lives apart from the student one, so the two sessions never mix.
const ADMIN_TOKEN_KEY = "unimind_admin_token";

// The admin token, or null when the admin is not signed in.
export function getAdminToken(): string | null {
  return typeof window === "undefined"
    ? null
    : sessionStorage.getItem(ADMIN_TOKEN_KEY);
}

// Sign the admin out.
export function clearAdminToken(): void {
  sessionStorage.removeItem(ADMIN_TOKEN_KEY);
}

// Call the API with the admin token. Errors come back as ApiError, like the student client.
async function adminRequest(
  path: string,
  init: RequestInit = {},
): Promise<Response> {
  const headers = new Headers(init.headers);
  headers.set("Content-Type", "application/json");
  const token = getAdminToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(`${env.apiUrl}${path}`, { ...init, headers });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new ApiError(
      response.status,
      body?.error?.code ?? "unknown_error",
      body?.error?.message ?? response.statusText,
      body?.error?.request_id ?? undefined,
    );
  }
  return response;
}

// POST /admin/login: sign the admin in and keep the token for this tab.
export async function adminLogin(
  username: string,
  password: string,
): Promise<void> {
  const response = await adminRequest("/admin/login", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
  const { access_token } = (await response.json()) as LoginResponse;
  sessionStorage.setItem(ADMIN_TOKEN_KEY, access_token);
}

// GET /admin/students: every student account.
export async function listStudents(): Promise<AdminStudent[]> {
  return (await adminRequest("/admin/students")).json();
}

// POST /admin/students: add a student account.
export async function createStudent(
  student: NewStudent,
): Promise<AdminStudent> {
  const response = await adminRequest("/admin/students", {
    method: "POST",
    body: JSON.stringify(student),
  });
  return response.json();
}

// DELETE /admin/students/{account_id}: delete an account and everything it owns.
export async function deleteStudent(accountId: number): Promise<void> {
  await adminRequest(`/admin/students/${accountId}`, { method: "DELETE" });
}
