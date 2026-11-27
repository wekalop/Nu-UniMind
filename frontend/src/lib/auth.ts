import { apiFetch } from "@/lib/api";

// Types below match docs/openapi.json. Update them when the auth endpoints change.

export type LoginRequest = {
  email: string;
  password: string;
};

export type LoginResponse = {
  access_token: string;
  token_type?: "bearer";
};

export type RequestCodeResponse = {
  email: string;
  expires_in_seconds: number;
};

export type VerifyCodeResponse = {
  registration_token: string;
};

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
