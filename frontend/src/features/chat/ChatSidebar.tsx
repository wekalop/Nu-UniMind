import Link from "next/link";

import Icon, { type IconName } from "@/components/Icon";
import UniMindBrand from "@/components/UniMindBrand";
import type { Profile } from "@/lib/profile";
import HistoryList from "./HistoryList";
import styles from "./ChatSidebar.module.css";

type Page = "home" | "chat" | "academics" | "procedures";

type ChatSidebarProps = {
  onSignOut: () => void;
  profile: Profile | null;
  // The page the student is on.
  current?: Page;
  // Recent chats show only on pages that can open one.
  onOpenConversation?: (conversationId: number) => void;
  activeConversationId?: number | null;
  historyRefreshKey?: number;
  recentLimit?: number;
};

const PAGES: { page: Page; href: string; label: string; icon: IconName }[] = [
  { page: "home", href: "/home", label: "Home", icon: "home" },
  { page: "chat", href: "/chat", label: "Ask UniMind", icon: "chat" },
  { page: "academics", href: "/academics", label: "My Academics", icon: "academics" },
  { page: "procedures", href: "/procedures", label: "University Procedures", icon: "document" },
];

// First and last name only, so a long full name fits the sidebar ("Hassan Medhat").
function shortName(name: string | null | undefined): string {
  const parts = name?.trim().split(/\s+/) ?? [];
  if (!parts[0]) return "Student";
  return parts.length > 1 ? `${parts[0]} ${parts[parts.length - 1]}` : parts[0];
}

// The initials of the short name ("HM").
function initials(name: string): string {
  return name
    .split(" ")
    .map((part) => Array.from(part)[0])
    .join("")
    .toUpperCase();
}

// The app's sidebar: navigation, recent chats, and the student's profile.
export default function ChatSidebar({
  onSignOut,
  profile,
  current = "chat",
  onOpenConversation,
  activeConversationId = null,
  historyRefreshKey,
  recentLimit,
}: ChatSidebarProps) {
  const name = shortName(profile?.name);

  return (
    <aside className={styles.sidebar}>
      <div className={styles.brand}>
        <UniMindBrand />
      </div>

      <nav className={styles.navigation} aria-label="Main navigation">
        {PAGES.map(({ page, href, label, icon }) => (
          <Link
            key={page}
            href={href}
            className={current === page ? styles.active : undefined}
            aria-current={current === page ? "page" : undefined}
          >
            <Icon name={icon} />
            <span>{label}</span>
            {current === page && <span className={styles.activeDot} />}
          </Link>
        ))}
      </nav>

      {onOpenConversation && (
        <section className={styles.recentChats} aria-labelledby="recent-chats-heading">
          <h2 id="recent-chats-heading">Recent chats</h2>
          <HistoryList
            activeConversationId={activeConversationId}
            onOpenConversation={onOpenConversation}
            refreshKey={historyRefreshKey}
            limit={recentLimit}
          />
        </section>
      )}

      <div className={styles.footer}>
        <div className={styles.profile}>
          <span className={styles.initials} aria-hidden="true">
            {initials(name)}
          </span>
          <div className={styles.profileDetails}>
            <strong title={profile?.name ?? undefined}>{name}</strong>
            {profile?.program ? (
              <span>
                {profile.program} · {profile.curriculum_version}
              </span>
            ) : (
              profile?.student_no && <span>ID {profile.student_no}</span>
            )}
            {profile?.record_source === "sample" && (
              <span className={styles.sampleBadge}>Sample record</span>
            )}
          </div>
        </div>
        <button type="button" onClick={onSignOut} className={styles.signOut}>
          <Icon name="signOut" size={16} />
          Sign out
        </button>
      </div>
    </aside>
  );
}
