"use client";

import { useEffect, useState } from "react";

import { ApiError } from "@/lib/api";
import {
  listConversations,
  type ConversationSummary,
} from "@/lib/history";

import styles from "./HistoryList.module.css";

const MODE_LABELS: Record<ConversationSummary["mode"], string> = {
  academic: "Academic",
  docs: "Docs",
};

type LoadState = "loading" | "ready" | "error";

type HistoryListProps = {
  activeConversationId: number | null;
  onOpenConversation: (conversationId: number) => void;
  // Changes after each saved answer, so the list reloads and shows the new or moved chat.
  refreshKey?: number;
  // Show only this many chats, as plain titles.
  limit?: number;
};

function describeError(error: unknown): string {
  if (error instanceof TypeError) {
    return "Unable to connect to UniMind. Check your internet connection and try again.";
  }

  return "Unable to load recent chats. Please try again.";
}

export default function HistoryList({
  activeConversationId,
  onOpenConversation,
  refreshKey = 0,
  limit,
}: HistoryListProps) {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [state, setState] = useState<LoadState>("loading");
  const [errorMessage, setErrorMessage] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();

    listConversations({ limit: limit ?? 50 }, controller.signal)
      .then((history) => {
        if (controller.signal.aborted) return;
        setConversations(history.conversations);
        setState("ready");
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        if (error instanceof ApiError && error.status === 401) return;
        setErrorMessage(describeError(error));
        setState("error");
      });

    return () => controller.abort();
  }, [attempt, refreshKey, limit]);

  function handleRetry() {
    setState("loading");
    setErrorMessage("");
    setAttempt((current) => current + 1);
  }

  if (state === "loading") {
    return <p className={styles.status}>Loading recent chats…</p>;
  }

  if (state === "error") {
    return (
      <div className={styles.error} role="alert">
        <p>{errorMessage}</p>
        <button
          type="button"
          className={styles.retry}
          onClick={handleRetry}
        >
          Try again
        </button>
      </div>
    );
  }

  if (conversations.length === 0) {
    return <p className={styles.status}>No recent chats yet.</p>;
  }

  return (
    <ul className={styles.list}>
      {conversations.map((conversation) => {
        const isActive = conversation.id === activeConversationId;

        return (
          <li key={conversation.id}>
            <button
              type="button"
              className={`${styles.item}${isActive ? ` ${styles.active}` : ""}`}
              onClick={() => onOpenConversation(conversation.id)}
              aria-current={isActive ? "true" : undefined}
            >
              <span className={styles.title} title={conversation.title}>
                {conversation.title}
              </span>
              {!limit && (
                <span className={styles.mode} data-mode={conversation.mode}>
                  {MODE_LABELS[conversation.mode]}
                </span>
              )}
            </button>
          </li>
        );
      })}
    </ul>
  );
}
