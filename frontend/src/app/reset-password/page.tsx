import AuthLayout from "@/components/AuthLayout";
import LoginIntroduction from "@/components/LoginIntroduction";
import RegisterForm from "@/components/RegisterForm";

import styles from "../page.module.css";

// /reset-password: set a new password with a code sent to the university email.
export default function ResetPasswordPage() {
  return (
    <AuthLayout introduction={<LoginIntroduction />}>
      <div className={styles.card}>
        <RegisterForm flow="reset" />
      </div>
    </AuthLayout>
  );
}
