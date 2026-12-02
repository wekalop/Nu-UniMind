import UniMindBrand from "@/components/UniMindBrand";
import styles from "./ChatSidebar.module.css";

type ChatSidebarProps = {
  onSignOut: () => void;
};

export default function ChatSidebar({
  onSignOut,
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
        <span className={styles.avatar}>
          ST
        </span>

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
