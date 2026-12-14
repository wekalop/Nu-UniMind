import AuthLayout from "@/components/AuthLayout";
import LoginIntroduction from "@/components/LoginIntroduction";
import OnboardingForm from "@/components/OnboardingForm";

import styles from "../page.module.css";

// /onboarding: the student picks their faculty, major and courses after the profile step.
export default function OnboardingPage() {
  return (
    <AuthLayout introduction={<LoginIntroduction />}>
      <div className={`${styles.card} ${styles.wideCard}`}>
        <OnboardingForm />
      </div>
    </AuthLayout>
  );
}
