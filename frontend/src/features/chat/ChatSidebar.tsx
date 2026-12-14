import UniMindBrand from "@/components/UniMindBrand";
import HistoryList from "./HistoryList";
import StudentAvatar from "./StudentAvatar";
import styles from "./ChatSidebar.module.css";

type ChatSidebarProps = {
  onSignOut: () => void;
  onOpenConversation: (conversationId: number) => void;
  activeConversationId: number | null;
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

export default function ChatSidebar({
  onSignOut,
  onOpenConversation,
  activeConversationId,
  historyRefreshKey = 0,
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
        <button type="button" disabled>
          Home
        </button>

        <button
          type="button"
          className={styles.active}
          aria-current="page"
        >
          Ask UniMind
          <span className={styles.activeDot} />
        </button>

        <button type="button" disabled>
          My Academics
        </button>

        <button type="button" disabled>
          University Procedures
        </button>
      </nav>

      <section className={styles.recentChats} aria-labelledby="recent-chats-heading">
        <h2 id="recent-chats-heading">Recent chats</h2>
        <HistoryList
          activeConversationId={activeConversationId}
          onOpenConversation={onOpenConversation}
          refreshKey={historyRefreshKey}
        />
      </section>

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
