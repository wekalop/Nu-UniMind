"use client";

import Link from "next/link";
import type { ReactNode } from "react";

import ChatSidebar from "@/features/chat/ChatSidebar";
import { useStudent } from "@/lib/useStudent";
import styles from "./academics.module.css";

type AcademicsShellProps = {
  children: ReactNode;
};

// The My Academics frame: sidebar and heading.
// Signed-out visitors go to sign in, and a student without a profile goes to set it up.
export default function AcademicsShell({ children }: AcademicsShellProps) {
  const { token, profile, signOut } = useStudent();

  if (!token) return null;

  return (
    <div className={styles.layout}>
      <ChatSidebar
        current="academics"
        onSignOut={signOut}
        profile={profile}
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
              Ask about this audit
            </Link>
          </div>
        </header>

        {children}
      </main>
    </div>
  );
}
