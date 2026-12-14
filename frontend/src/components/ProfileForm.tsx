"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, useSyncExternalStore, type FormEvent } from "react";

import { ApiError } from "@/lib/api";
import { getProfile, saveProfile } from "@/lib/profile";
import { getAccessToken, SESSION_CHANGE_EVENT } from "@/lib/session";
import formStyles from "./LoginForm.module.css";
import styles from "./RegisterForm.module.css";

// Re-render when the token changes (sign in or sign out in another tab).
function subscribe(callback: () => void) {
  window.addEventListener("storage", callback);
  window.addEventListener(SESSION_CHANGE_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(SESSION_CHANGE_EVENT, callback);
  };
}

// Turn an API error into a sentence for the student.
function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === "validation_error") return "Please check your name and student ID.";
    return error.message;
  }
  if (error instanceof TypeError) return "Unable to reach UniMind. Please try again.";
  return "Something went wrong. Please try again.";
}

// The step right after registration: the student's full name and university ID.
// Also shown to a signed-in student whose profile is still empty.
export default function ProfileForm() {
  const router = useRouter();
  const token = useSyncExternalStore(subscribe, getAccessToken, () => null);
  const [name, setName] = useState("");
  const [studentNo, setStudentNo] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState("");

  // Signed-out visitors go to sign in; a saved profile is shown so it can be changed.
  useEffect(() => {
    if (!getAccessToken()) {
      router.replace("/");
      return;
    }
    getProfile()
      .then((profile) => {
        setName((current) => current || profile.name || "");
        setStudentNo((current) => current || profile.student_no || "");
      })
      .catch(() => {});
  }, [router, token]);

  // Save the profile, then set up the academic record.
  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isSaving) return;
    setIsSaving(true);
    setError("");
    try {
      await saveProfile(name.trim(), studentNo.trim());
      router.replace("/onboarding");
    } catch (caught: unknown) {
      setError(errorMessage(caught));
      setIsSaving(false);
    }
  }

  if (!token) {
    return null;
  }

  return (
    <form className={formStyles.form} method="post" onSubmit={handleSubmit}>
      <p className={styles.stepLabel}>Almost there</p>

      <header className={formStyles.heading}>
        <h2>Tell us about you</h2>
        <p>UniMind uses your name and student ID to set up your academic profile.</p>
      </header>

      <div>
        <label htmlFor="profile-name">Full name</label>
        <input
          id="profile-name"
          name="name"
          type="text"
          autoComplete="name"
          minLength={2}
          maxLength={150}
          value={name}
          onChange={(event) => setName(event.target.value)}
          required
        />
      </div>

      <div>
        <label htmlFor="profile-student-no">Student ID</label>
        <input
          id="profile-student-no"
          name="student_no"
          type="text"
          inputMode="numeric"
          pattern="[0-9]{4,12}"
          maxLength={12}
          title="Your university ID number, digits only"
          aria-describedby="profile-student-no-hint"
          value={studentNo}
          onChange={(event) => setStudentNo(event.target.value.replace(/\D/g, ""))}
          required
        />
        <p id="profile-student-no-hint" className={styles.hint}>
          The number on your student card, digits only.
        </p>
      </div>

      {error && (
        <p className={formStyles.error} role="alert">
          {error}
        </p>
      )}

      <button type="submit" disabled={isSaving}>
        {isSaving ? "Saving…" : "Save and continue"}
      </button>
    </form>
  );
}
