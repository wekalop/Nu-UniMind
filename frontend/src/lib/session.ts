const TOKEN_KEY = "unimind_access_token";

export const SESSION_CHANGE_EVENT = "unimind-session-change";

export function saveAccessToken(token: string): void {
  sessionStorage.setItem(TOKEN_KEY, token);
  window.dispatchEvent(new Event(SESSION_CHANGE_EVENT));
}

export function getAccessToken(): string | null {
  if (typeof window === "undefined") {
    return null;
  }

  return sessionStorage.getItem(TOKEN_KEY);
}

// The student id inside the token (its "sub"), for display only; the API still verifies the token.
export function getStudentId(token: string): string {
  try {
    const payload = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    return String(JSON.parse(atob(payload)).sub ?? "student");
  } catch {
    return "student";
  }
}

export function clearAccessToken(): void {
  if (typeof window !== "undefined") {
    sessionStorage.removeItem(TOKEN_KEY);
    window.dispatchEvent(new Event(SESSION_CHANGE_EVENT));
  }
}
