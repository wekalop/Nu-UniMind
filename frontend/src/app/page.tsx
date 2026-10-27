import { env } from "@/lib/env";

import styles from "./page.module.css";

export default function HomePage() {
  return (
    <main className={styles.main}>
      <div className={styles.card}>
        <span className={styles.mark} aria-hidden>
          U
        </span>
        <h1 className={styles.title}>UniMind</h1>
        <p className={styles.subtitle}>Your AI university companion. Workspace coming soon.</p>
        <span className={styles.badge}>env: {env.appEnv}</span>
      </div>
    </main>
  );
}
