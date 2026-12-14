import AuthLayout from "@/components/AuthLayout";
import LoginIntroduction from "@/components/LoginIntroduction";
import ProfileForm from "@/components/ProfileForm";

import styles from "../page.module.css";

// /profile: the student's name and university ID, asked right after registration.
export default function ProfilePage() {
  return (
    <AuthLayout introduction={<LoginIntroduction />}>
      <div className={styles.card}>
        <ProfileForm />
      </div>
    </AuthLayout>
  );
}
