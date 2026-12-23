"use client";

import Link from "next/link";
import type { ReactNode } from "react";

import ChatSidebar from "@/features/chat/ChatSidebar";
import { useStudent } from "@/lib/useStudent";
import styles from "./procedures.module.css";

type ProceduresShellProps = {
  title: string;
  subtitle?: string;
  back: { href: string; label: string };
  children: ReactNode;
};

// The University Procedures frame: sidebar, a link back, and the heading.
export default function ProceduresShell({ title, subtitle, back, children }: ProceduresShellProps) {
  const { token, profile, signOut } = useStudent();

  if (!token) return null;

  return (
    <div className={styles.layout}>
      <ChatSidebar
        current="procedures"
        onSignOut={signOut}
        profile={profile}
      />

      <main className={styles.main}>
        <header>
          <Link href={back.href} className={styles.back}>
            ← {back.label}
          </Link>
          <h1>{title}</h1>
          {subtitle && <p className={styles.muted}>{subtitle}</p>}
        </header>

        {children}
      </main>
    </div>
  );
}
