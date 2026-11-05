import AuthLayout from "@/components/AuthLayout";
import LoginForm from "@/components/LoginForm";
import LoginIntroduction from "@/components/LoginIntroduction";

import styles from "./page.module.css";

export default function HomePage() {
  return (
    <AuthLayout introduction={<LoginIntroduction />}>
      <div className={styles.card}>
        <LoginForm />
      </div>
    </AuthLayout>
  );
}
