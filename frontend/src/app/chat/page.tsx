"use client";

import { useEffect, useSyncExternalStore } from "react";
import { useRouter } from "next/navigation";

import {
  clearAccessToken,
  getAccessToken,
  SESSION_CHANGE_EVENT,
} from "@/lib/session";

function subscribe(callback: () => void) {
  window.addEventListener("storage", callback);
  window.addEventListener(SESSION_CHANGE_EVENT, callback);

  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(SESSION_CHANGE_EVENT, callback);
  };
}

export default function ChatPage() {
  const router = useRouter();

  const token = useSyncExternalStore(
    subscribe,
    getAccessToken,
    () => null,
  );

  useEffect(() => {
    if (!getAccessToken()) {
      router.replace("/");
    }
  }, [router, token]);

  function handleSignOut() {
    clearAccessToken();
    router.replace("/");
  }

  if (!token) {
    return null;
  }

  return (
    <main>
      <h1>UniMind Chat</h1>

      <button type="button" onClick={handleSignOut}>
        Sign out
      </button>
    </main>
  );
}
