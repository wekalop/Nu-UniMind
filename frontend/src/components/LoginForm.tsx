"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState, type FormEvent } from "react";

import { ApiError } from "@/lib/api";
import { login } from "@/lib/auth";
import { saveAccessToken } from "@/lib/session";
import styles from "./LoginForm.module.css";

export default function LoginForm() {
  const router = useRouter();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const requestInProgress = useRef(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (requestInProgress.current) return;

    const formData = new FormData(event.currentTarget);
    const email = String(formData.get("email") ?? "").trim();
    const password = String(formData.get("password") ?? "");

    requestInProgress.current = true;
    setIsSubmitting(true);
    setError("");
    setStatus("");

    try {
      const response = await login({ email, password });

      saveAccessToken(response.access_token);

      setStatus("Sign-in successful.");

      router.replace("/home");
    } catch (error: unknown) {
      if (error instanceof ApiError && error.status === 401) {
        setError("Incorrect email or password. Please try again.");
      } else if (error instanceof ApiError && error.status === 422) {
        setError("Please check your email and password, then try again.");
      } else if (error instanceof TypeError) {
        setError(
          "Unable to reach the sign-in service. Please try again.",
        );
      } else {
        setError("Sign-in is unavailable right now. Please try again.");
      }
    } finally {
      requestInProgress.current = false;
      setIsSubmitting(false);
    }
  }

  return (
    <form className={styles.form} method="post" onSubmit={handleSubmit}>
      <header className={styles.heading}>
        <h2>Sign in</h2>
        <p>Use your university email and password.</p>
      </header>

      <div>
        <label htmlFor="login-email">University email</label>
        <input
          id="login-email"
          name="email"
          type="email"
          autoComplete="username"
          required
        />
      </div>

      <div>
        <div className={styles.labelRow}>
          <label htmlFor="login-password">Password</label>
          <Link href="/reset-password">Forgot password?</Link>
        </div>
        <input
          id="login-password"
          name="password"
          type="password"
          autoComplete="current-password"
          required
        />
      </div>

      {error && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}

      <button type="submit" disabled={isSubmitting}>
        {isSubmitting ? "Signing in…" : "Sign in"}
      </button>

      <p className={styles.status} role="status">
        {status}
      </p>
      <p className={styles.createAccount}>
        New to UniMind? <Link href="/register">Create an account</Link>
      </p>
      <p className={styles.createAccount}>
        <Link href="/admin/login">Admin sign in</Link>
      </p>
      <aside className={styles.notice}>
        <svg
          className={styles.noticeIcon}
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
          aria-hidden="true"
        >
          <circle cx="12" cy="12" r="9" />
          <path d="M12 11v6M12 7h.01" />
        </svg>

        <p>
          The Academic assistant uses your university record to answer questions
          about your studies. For university procedures, use the Docs assistant.
        </p>
      </aside>
    </form>
  );
}
