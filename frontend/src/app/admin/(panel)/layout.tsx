"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import type { ReactNode } from "react";

import UniMindBrand from "@/components/UniMindBrand";
import { clearAdminToken } from "@/lib/admin";

import styles from "../admin.module.css";

// The admin areas in the sidebar. Students is the only one, so it is always the current page.
// Later areas (catalog, records, conversations, settings) are added here with their own page.
const SECTIONS = [{ href: "/admin", label: "Students" }];

// Shell for the signed-in admin pages: the navy sidebar with the admin areas, then the page.
export default function AdminPanelLayout({
  children,
}: {
  children: ReactNode;
}) {
  const router = useRouter();

  // Forget the admin token and go back to the admin sign-in page.
  function signOut() {
    clearAdminToken();
    router.replace("/admin/login");
  }

  return (
    <div className={styles.layout}>
      <aside className={styles.sidebar}>
        <UniMindBrand />
        <p className={styles.sidebarLabel}>Admin</p>
        <nav aria-label="Admin navigation" className={styles.navigation}>
          {SECTIONS.map((section) => (
            <Link
              key={section.href}
              href={section.href}
              className={styles.active}
              aria-current="page"
            >
              {section.label}
              <span className={styles.activeDot} />
            </Link>
          ))}
        </nav>
        <button type="button" className={styles.signOut} onClick={signOut}>
          Sign out
        </button>
      </aside>
      <main className={styles.main}>{children}</main>
    </div>
  );
}
