import styles from "./Avatar.module.css";

type AssistantAvatarProps = {
  // The spark twinkles while the assistant is thinking.
  thinking?: boolean;
};

// UniMind's assistant mark: the app's gold U holding a spark (same as /brand/assistant-mark.svg).
export default function AssistantAvatar({ thinking = false }: AssistantAvatarProps) {
  return (
    <svg
      className={styles.avatar}
      viewBox="0 0 64 64"
      aria-hidden="true"
      focusable="false"
    >
      <rect width="64" height="64" rx="16" fill="#FFC738" />
      <path
        d="M20 16v16a12 12 0 0 0 24 0V16"
        fill="none"
        stroke="#001751"
        strokeWidth="7"
        strokeLinecap="round"
      />
      <path
        className={thinking ? styles.sparkThinking : undefined}
        d="M32 17C33 22 34 23 39 24C34 25 33 26 32 31C31 26 30 25 25 24C30 23 31 22 32 17Z"
        fill="#137AC0"
      />
    </svg>
  );
}
