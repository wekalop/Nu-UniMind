"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import UniMindBrand from "@/components/UniMindBrand";
import { ApiError } from "@/lib/api";
import { adminLogin } from "@/lib/admin";

import styles from "../admin.module.css";

// /admin/login: the admin's own sign-in page, separate from the student one.
export default function AdminLoginPage() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Sign in, then open the students page.
  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setIsSubmitting(true);
    try {
      await adminLogin(username.trim(), password);
      router.replace("/admin");
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : "Something went wrong. Try again.",
      );
      setIsSubmitting(false);
    }
  }

  return (
    <div className={styles.loginPage}>
      <UniMindBrand />
      <form className={styles.loginCard} onSubmit={handleSubmit}>
        <div>
          <h1>Admin sign in</h1>
          <p>Manage student accounts.</p>
        </div>
        <label>
          Username
          <input
            required
            autoComplete="username"
            value={username}
            onChange={(event) => setUsername(event.target.value)}
          />
        </label>
        <label>
          Password
          <input
            type="password"
            required
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </label>
        <button
          type="submit"
          className={styles.primary}
          disabled={isSubmitting}
        >
          {isSubmitting ? "Signing in…" : "Sign in"}
        </button>
        {error && (
          <p className={styles.error} role="alert">
            {error}
          </p>
        )}
      </form>
    </div>
  );
}
