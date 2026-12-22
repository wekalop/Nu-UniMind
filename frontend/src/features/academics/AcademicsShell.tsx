"use client";

import Link from "next/link";
import type { ReactNode } from "react";

import ChatSidebar from "@/features/chat/ChatSidebar";
import { getStudentId } from "@/lib/session";
import { useStudent } from "@/lib/useStudent";
import styles from "./academics.module.css";

type AcademicsShellProps = {
  tab: "audit" | "what-if";
  children: ReactNode;
};

// The My Academics frame: sidebar, heading, and the Graduation audit / What-if plans tabs.
// Signed-out visitors go to sign in, and a student without a profile goes to set it up.
export default function AcademicsShell({ tab, children }: AcademicsShellProps) {
  const { token, profile, signOut } = useStudent();

  if (!token) return null;

  return (
    <div className={styles.layout}>
      <ChatSidebar
        current="academics"
        onSignOut={signOut}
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
