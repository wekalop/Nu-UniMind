import AuthLayout from "@/components/AuthLayout";
import { env } from "@/lib/env";

import styles from "./page.module.css";

export default function HomePage() {
  return (
    <AuthLayout
      introduction={
        <div>
          <h1 className={styles.heroTitle}>
            Clear answers about your studies and university services.
          </h1>
          <p className={styles.heroDescription}>
            Ask in your own words. UniMind checks the bylaws, your record
            and the official guides, then tells you what applies and
            what to do next.
          </p>
        </div>
      }
    >
      <div className={styles.card}>
        <h2 className={styles.title}>UniMind</h2>
        <p className={styles.subtitle}>
          Your AI university companion. Workspace coming soon.
        </p>
        <span className={styles.badge}>env: {env.appEnv}</span>
      </div>
    </AuthLayout>
  );
}
