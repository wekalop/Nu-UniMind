import Link from "next/link";

import UniMindBrand from "@/components/UniMindBrand";
import HistoryList from "./HistoryList";
import StudentAvatar from "./StudentAvatar";
import styles from "./ChatSidebar.module.css";

type ChatSidebarProps = {
  onSignOut: () => void;
  // The page the student is on; recent chats show on the chat page only.
  current?: "home" | "chat" | "academics" | "procedures";
  onOpenConversation?: (conversationId: number) => void;
  activeConversationId?: number | null;
  historyRefreshKey?: number;
  studentId: string;
  name: string | null;
  studentNo: string | null;
};

// First and last name only, so a long full name fits the sidebar ("Hassan Medhat").
function shortName(name: string | null): string {
  const parts = name?.trim().split(/\s+/) ?? [];
  if (!parts.length || !parts[0]) return "Student";
  return parts.length > 1 ? `${parts[0]} ${parts[parts.length - 1]}` : parts[0];
}

// The app's sidebar: navigation, recent chats on the chat page, and the student's profile.
export default function ChatSidebar({
  onSignOut,
  current = "chat",
  onOpenConversation,
  activeConversationId = null,
  historyRefreshKey,
  studentId,
  name,
  studentNo,
}: ChatSidebarProps) {
  return (
    <aside className={styles.sidebar}>
      <div className={styles.brand}>
        <UniMindBrand />
      </div>

      <nav
        className={styles.navigation}
        aria-label="Main navigation"
      >
        <Link
          href="/home"
          className={current === "home" ? styles.active : undefined}
          aria-current={current === "home" ? "page" : undefined}
        >
          Home
          {current === "home" && <span className={styles.activeDot} />}
        </Link>

        <Link
          href="/chat"
          className={current === "chat" ? styles.active : undefined}
          aria-current={current === "chat" ? "page" : undefined}
        >
          Ask UniMind
          {current === "chat" && <span className={styles.activeDot} />}
        </Link>

        <Link
          href="/academics"
          className={current === "academics" ? styles.active : undefined}
          aria-current={current === "academics" ? "page" : undefined}
        >
          My Academics
          {current === "academics" && <span className={styles.activeDot} />}
        </Link>

        <Link
          href="/procedures"
          className={current === "procedures" ? styles.active : undefined}
          aria-current={current === "procedures" ? "page" : undefined}
        >
          University Procedures
          {current === "procedures" && <span className={styles.activeDot} />}
        </Link>
      </nav>

      {onOpenConversation && (
        <section className={styles.recentChats} aria-labelledby="recent-chats-heading">
          <h2 id="recent-chats-heading">Recent chats</h2>
          <HistoryList
            activeConversationId={activeConversationId}
            onOpenConversation={onOpenConversation}
            refreshKey={historyRefreshKey}
          />
        </section>
      )}

      <div className={styles.profile}>
        <StudentAvatar seed={studentId} size={40} />

        <div className={styles.profileDetails}>
          <strong className={styles.profileName} title={name ?? undefined}>
            {shortName(name)}
          </strong>
          {studentNo && <span className={styles.profileId}>ID {studentNo}</span>}

          <button
            type="button"
            onClick={onSignOut}
            className={styles.signOut}
          >
            Sign out
          </button>
        </div>
      </div>
    </aside>
  );
}
