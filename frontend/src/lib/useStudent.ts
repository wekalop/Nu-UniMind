"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, useSyncExternalStore } from "react";

import { getProfile, type Profile } from "@/lib/profile";
import { clearAccessToken, getAccessToken, SESSION_CHANGE_EVENT } from "@/lib/session";

// Re-render when the token changes (sign in or sign out in another tab).
function subscribe(callback: () => void) {
  window.addEventListener("storage", callback);
  window.addEventListener(SESSION_CHANGE_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(SESSION_CHANGE_EVENT, callback);
  };
}

// The signed-in student's token and profile, for pages behind sign-in. Signed-out visitors go to
// sign in, and a student without a profile goes to set it up.
export function useStudent() {
  const router = useRouter();
  const token = useSyncExternalStore(subscribe, getAccessToken, () => null);
  const [profile, setProfile] = useState<Profile | null>(null);

  useEffect(() => {
    if (!getAccessToken()) {
      router.replace("/");
      return;
    }
    let cancelled = false;
    getProfile()
      .then((loaded) => {
        if (cancelled) return;
        if (!loaded.name || !loaded.student_no) router.replace("/profile");
        else setProfile(loaded);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [router, token]);

  // Sign out and go back to sign in.
  function signOut() {
    clearAccessToken();
    router.replace("/");
  }

  return { token, profile, signOut };
}
