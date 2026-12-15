"use client";

import { useEffect, useRef } from "react";
import HistoryList from "./HistoryList";
import styles from "./MobileNavigation.module.css";

type MobileNavigationProps = {
  activeConversationId: number | null;
  onOpenConversation: (conversationId: number) => void;
  historyRefreshKey?: number;
};

export default function MobileNavigation({
  activeConversationId,
  onOpenConversation,
  historyRefreshKey,
}: MobileNavigationProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const historyButtonRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const mediaQuery = window.matchMedia("(max-width: 800px)");

    function handleViewportChange() {
      if (!mediaQuery.matches && dialogRef.current?.open) {
        dialogRef.current.close();
        document.getElementById("chat-heading")?.focus();
      }
    }

    mediaQuery.addEventListener("change", handleViewportChange);

    return () => {
      mediaQuery.removeEventListener("change", handleViewportChange);
    };
  }, []);

  function openHistory() {
    dialogRef.current?.showModal();
  }

  function closeHistory() {
    dialogRef.current?.close();
  }

  function handleOpenConversation(conversationId: number) {
    closeHistory();
    onOpenConversation(conversationId);
  }

  return (
    <div className={styles.mobileNavigation}>
      <nav
        className={styles.navigation}
        aria-label="Mobile navigation"
      >
        <button
          type="button"
          className={styles.navButton}
          disabled
        >
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            aria-hidden="true"
          >
            <path d="m3 10 9-7 9 7v11H3z" />
            <path d="M9 21v-8h6v8" />
          </svg>
          <span>Home</span>
        </button>

        <button
          type="button"
          className={`${styles.navButton} ${styles.active}`}
          aria-current="page"
          onClick={() => {
            document
              .getElementById("chat-heading")
              ?.focus();
          }}
        >
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            aria-hidden="true"
          >
            <path d="M21 11.5a8.5 8.5 0 0 1-8.5 8.5H4l2-4a8.5 8.5 0 1 1 15-4.5Z" />
          </svg>
          <span>Ask</span>
        </button>

        <button
          type="button"
          className={styles.navButton}
          disabled
        >
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            aria-hidden="true"
          >
            <path d="m2 9 10-5 10 5-10 5z" />
            <path d="M6 11v6l6 3 6-3v-6" />
          </svg>
          <span>Study</span>
        </button>

        <button
          type="button"
          className={styles.navButton}
          disabled
        >
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            aria-hidden="true"
          >
            <path d="M6 3h8l4 4v14H6z" />
            <path d="M14 3v5h5M9 12h6M9 16h6" />
          </svg>
          <span>Docs</span>
        </button>

        <button
          ref={historyButtonRef}
          type="button"
          className={styles.navButton}
          onClick={openHistory}
          aria-haspopup="dialog"
          aria-controls="mobile-history-dialog"
        >
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            aria-hidden="true"
          >
            <circle cx="12" cy="12" r="9" />
            <path d="M12 7v5l3 2" />
          </svg>
          <span>History</span>
        </button>
      </nav>

      <dialog
        ref={dialogRef}
        id="mobile-history-dialog"
        className={styles.dialog}
        aria-labelledby="mobile-history-heading"
        onClose={() => {
          if (window.matchMedia("(max-width: 800px)").matches) {
            historyButtonRef.current?.focus();
          } else {
            document.getElementById("chat-heading")?.focus();
          }
        }}
      >
        <div className={styles.dialogHeader}>
          <h2 id="mobile-history-heading">
            Recent chats
          </h2>

          <button
            type="button"
            className={styles.closeButton}
            onClick={closeHistory}
            aria-label="Close recent chats"
          >
            Close
          </button>
        </div>

        <div className={styles.historyContent}>
          <HistoryList
            activeConversationId={activeConversationId}
            onOpenConversation={handleOpenConversation}
            refreshKey={historyRefreshKey}
          />
        </div>
      </dialog>
    </div>
  );
}
