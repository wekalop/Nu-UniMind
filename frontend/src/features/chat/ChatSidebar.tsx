import UniMindBrand from "@/components/UniMindBrand";
import StudentAvatar from "./StudentAvatar";
import styles from "./ChatSidebar.module.css";

type ChatSidebarProps = {
  onSignOut: () => void;
  studentId: string;
};

export default function ChatSidebar({
  onSignOut,
  studentId,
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

      <section className={styles.recentChats}>
        <h2>Recent chats</h2>
        <p>No recent chats yet.</p>
      </section>

      <div className={styles.profile}>
        <StudentAvatar seed={studentId} size={40} />

        <div className={styles.profileDetails}>
          <strong>Student</strong>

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
