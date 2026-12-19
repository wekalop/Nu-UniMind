"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, useSyncExternalStore, type ReactNode } from "react";

import ChatSidebar from "@/features/chat/ChatSidebar";
import { getProfile, type Profile } from "@/lib/profile";
import {
  clearAccessToken,
  getAccessToken,
  getStudentId,
  SESSION_CHANGE_EVENT,
} from "@/lib/session";
import styles from "./academics.module.css";

type AcademicsShellProps = {
  tab: "audit" | "what-if";
  children: ReactNode;
};

// Re-render when the token changes (sign in or sign out in another tab).
function subscribe(callback: () => void) {
  window.addEventListener("storage", callback);
  window.addEventListener(SESSION_CHANGE_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(SESSION_CHANGE_EVENT, callback);
  };
}

// The My Academics frame: sidebar, heading, and the Graduation audit / What-if plans tabs.
// Signed-out visitors go to sign in, and a student without a profile goes to set it up.
export default function AcademicsShell({ tab, children }: AcademicsShellProps) {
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
  function handleSignOut() {
    clearAccessToken();
    router.replace("/");
  }

  if (!token) return null;

  return (
    <div className={styles.layout}>
      <ChatSidebar
        current="academics"
        onSignOut={handleSignOut}
        studentId={getStudentId(token)}
        name={profile?.name ?? null}
        studentNo={profile?.student_no ?? null}
      />

      <main className={styles.main}>
        <header className={styles.header}>
          <div className={styles.headingRow}>
            <div>
              <p className={styles.subtitle}>
                {profile?.program
                  ? `${profile.program} · ${profile.curriculum_version} curriculum`
                  : "\u00a0"}
                {profile?.record_source === "sample" && (
                  <span className={styles.sampleBadge}>Sample record</span>
                )}
              </p>
              <h1>My Academics</h1>
            </div>
            <Link href="/chat" className={styles.askButton}>
              {tab === "audit" ? "Ask about this audit" : "Ask about this plan"}
            </Link>
          </div>

          <nav className={styles.tabs} aria-label="My Academics views">
            <Link href="/academics" aria-current={tab === "audit" ? "page" : undefined}>
              Graduation audit
            </Link>
            <Link href="/academics/what-if" aria-current={tab === "what-if" ? "page" : undefined}>
              What-if plans
            </Link>
          </nav>
        </header>

        {children}
      </main>
    </div>
  );
}
