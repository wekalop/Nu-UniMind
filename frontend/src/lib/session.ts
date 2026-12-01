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

export function clearAccessToken(): void {
  if (typeof window !== "undefined") {
    sessionStorage.removeItem(TOKEN_KEY);
    window.dispatchEvent(new Event(SESSION_CHANGE_EVENT));
  }
}
