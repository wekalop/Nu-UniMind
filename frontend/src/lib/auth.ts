import { apiFetch } from "@/lib/api";
import type { components } from "@/lib/api-schema";

// Types below are generated from docs/openapi.json. Do not edit them by hand.

export type LoginRequest = components["schemas"]["LoginRequest"];
export type LoginResponse = components["schemas"]["LoginResponse"];
export type RequestCodeResponse = components["schemas"]["RequestCodeResponse"];
export type VerifyCodeResponse = components["schemas"]["VerifyCodeResponse"];
export type ResetTokenResponse = components["schemas"]["ResetTokenResponse"];

// Send a POST with a JSON body and return the typed response.
function post<T>(path: string, body: unknown): Promise<T> {
  return apiFetch<T>(path, { method: "POST", body: JSON.stringify(body) });
}

// POST /auth/login: sign in with the university email and password.
export async function login(credentials: LoginRequest): Promise<LoginResponse> {
  return post<LoginResponse>("/auth/login", credentials);
}

// POST /auth/register/request-code: email a 6-digit code to <username>@nu.edu.eg.
export async function requestCode(username: string): Promise<RequestCodeResponse> {
  return post<RequestCodeResponse>("/auth/register/request-code", { username });
}

// POST /auth/register/verify: check the code and get a short-lived registration token.
export async function verifyCode(username: string, code: string): Promise<VerifyCodeResponse> {
  return post<VerifyCodeResponse>("/auth/register/verify", { username, code });
}

// POST /auth/register/password: create the account and get a login token.
export async function setPassword(
  registrationToken: string,
  password: string,
): Promise<LoginResponse> {
  return post<LoginResponse>("/auth/register/password", {
    registration_token: registrationToken,
    password,
  });
}

// POST /auth/password-reset/request-code: email a code to reset a forgotten password.
export async function requestResetCode(username: string): Promise<RequestCodeResponse> {
  return post<RequestCodeResponse>("/auth/password-reset/request-code", { username });
}

// POST /auth/password-reset/verify: check the code and get a short-lived reset token.
export async function verifyResetCode(username: string, code: string): Promise<ResetTokenResponse> {
  return post<ResetTokenResponse>("/auth/password-reset/verify", { username, code });
}

// POST /auth/password-reset/password: set the new password and get a login token.
export async function resetPassword(resetToken: string, password: string): Promise<LoginResponse> {
  return post<LoginResponse>("/auth/password-reset/password", {
    reset_token: resetToken,
    password,
  });
}
