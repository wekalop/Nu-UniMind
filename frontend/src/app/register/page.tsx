import AuthLayout from "@/components/AuthLayout";
import LoginIntroduction from "@/components/LoginIntroduction";
import RegisterForm from "@/components/RegisterForm";

import styles from "../page.module.css";

// /register: create an account with the university email.
export default function RegisterPage() {
  return (
    <AuthLayout introduction={<LoginIntroduction />}>
      <div className={styles.card}>
        <RegisterForm />
      </div>
    </AuthLayout>
  );
}
