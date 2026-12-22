"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import Markdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";

import { ApiError } from "@/lib/api";
import { savePendingQuestion } from "@/lib/pendingQuestion";
import { getProcedure, type ProcedureDetail } from "@/lib/procedures";
import { getAccessToken } from "@/lib/session";
import ProceduresShell from "./ProceduresShell";
import styles from "./procedures.module.css";

type Load =
  | { state: "loading" }
  | { state: "ready"; guide: ProcedureDetail }
  | { state: "not-found" }
  | { state: "error" };

// Guide links go to university sites, so they open in a new tab. Wide tables scroll on phones.
const GUIDE_PARTS: Components = {
  a: ({ href, children }) => (
    <a href={href} target="_blank" rel="noreferrer">
      {children}
    </a>
  ),
  table: ({ children }) => (
    <div className={styles.tableScroll}>
      <table>{children}</table>
    </div>
  ),
};

// /procedures/{slug}: one service's guide, and a way to ask the Docs Assistant about it.
export default function ProcedurePage({ slug }: { slug: string }) {
  const router = useRouter();
  const [load, setLoad] = useState<Load>({ state: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!getAccessToken()) return;
    let cancelled = false;
    getProcedure(slug)
      .then((guide) => !cancelled && setLoad({ state: "ready", guide }))
      .catch((error: unknown) => {
        if (cancelled) return;
        const notFound = error instanceof ApiError && error.status === 404;
        setLoad({ state: notFound ? "not-found" : "error" });
      });
    return () => {
      cancelled = true;
    };
  }, [slug, attempt]);

  const guide = load.state === "ready" ? load.guide : null;

  // Open the chat, which asks the Docs Assistant about this service.
  function ask(title: string) {
    savePendingQuestion({ mode: "docs", question: `What are the steps for the ${title} service?` });
    router.push("/chat");
  }

  return (
    <ProceduresShell
      title={guide?.title ?? (load.state === "not-found" ? "Service not found" : "University Procedures")}
      subtitle={guide?.category}
      back={{ href: "/procedures", label: "All services" }}
    >
      {load.state === "loading" && (
        <p className={styles.muted} role="status">
          Loading the guide…
        </p>
      )}

      {load.state === "not-found" && <p>This service isn&apos;t in the catalog.</p>}

      {load.state === "error" && (
        <div className={styles.errorBox} role="alert">
          <p>Unable to load this guide. Please try again.</p>
          <button
            type="button"
            onClick={() => {
              setLoad({ state: "loading" });
              setAttempt((n) => n + 1);
            }}
          >
            Try again
          </button>
        </div>
      )}

      {guide && (
        <>
          <article className={styles.guide}>
            <Markdown remarkPlugins={[remarkGfm]} components={GUIDE_PARTS}>
              {guide.content}
            </Markdown>
          </article>
          <button type="button" className={styles.askButton} onClick={() => ask(guide.title)}>
            Ask the Docs Assistant about this
          </button>
        </>
      )}
    </ProceduresShell>
  );
}
