"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import { ApiError } from "@/lib/api";
import { requestCode, setPassword, verifyCode } from "@/lib/auth";
import formStyles from "./LoginForm.module.css";
import styles from "./RegisterForm.module.css";

type Step = "username" | "code" | "password" | "done";

const UNIVERSITY_DOMAIN = "@nu.edu.eg";

// Turn an API error into a sentence for the student.
function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === "validation_error") return "Please check what you typed and try again.";
    return error.message;
  }
  if (error instanceof TypeError) return "Unable to reach UniMind. Please try again.";
  return "Something went wrong. Please try again.";
}

// The three registration screens: university username, emailed code, password.
export default function RegisterForm() {
  const [step, setStep] = useState<Step>("username");
  const [username, setUsername] = useState("");
  const [registrationToken, setRegistrationToken] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // Run one API call with the shared loading and error handling.
  async function run(action: () => Promise<void>) {
    if (isSubmitting) return;
    setIsSubmitting(true);
    setError("");
    setNotice("");
    try {
      await action();
    } catch (caught: unknown) {
      if (caught instanceof ApiError && caught.code === "registration_expired") {
        setStep("username");
      }
      setError(errorMessage(caught));
    } finally {
      setIsSubmitting(false);
    }
  }

  // Step 1: send the code to the university email.
  function handleUsername(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const value = String(new FormData(event.currentTarget).get("username") ?? "").trim();
    void run(async () => {
      await requestCode(value);
      setUsername(value);
      setStep("code");
    });
  }

  // Step 2: check the code and keep the registration token for the last step.
  function handleCode(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const code = String(new FormData(event.currentTarget).get("code") ?? "").trim();
    void run(async () => {
      const response = await verifyCode(username, code);
      setRegistrationToken(response.registration_token);
      setStep("password");
    });
  }

  // Ask for a new code on the code screen.
  function handleResend() {
    void run(async () => {
      await requestCode(username);
      setNotice("A new code is on its way.");
    });
  }

  // Step 3: create the account. The login token is not kept yet; KAN-8 (token handling)
  // stores it and opens onboarding.
  function handlePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const password = String(form.get("password") ?? "");
    if (password !== String(form.get("confirm") ?? "")) {
      setError("The two passwords do not match.");
      return;
    }
    void run(async () => {
      await setPassword(registrationToken, password);
      setStep("done");
    });
  }

  const email = `${username}${UNIVERSITY_DOMAIN}`;
  const stepNumber = { username: 1, code: 2, password: 3, done: 3 }[step];

  const feedback = (
    <>
      {error && (
        <p className={formStyles.error} role="alert">
          {error}
        </p>
      )}
      <p className={formStyles.status} role="status">
        {notice}
      </p>
    </>
  );

  if (step === "done") {
    return (
      <div className={formStyles.form}>
        <header className={formStyles.heading}>
          <h2>Account created</h2>
          <p>
            {email} is verified and your password is set. Sign in to continue to your academic
            record.
          </p>
        </header>
        <Link className={styles.primaryLink} href="/">
          Go to sign in
        </Link>
      </div>
    );
  }

  return (
    <div className={formStyles.form}>
      <p className={styles.stepLabel}>Step {stepNumber} of 3</p>

      {step === "username" && (
        <form className={formStyles.form} onSubmit={handleUsername}>
          <header className={formStyles.heading}>
            <h2>Create account</h2>
            <p>Type the part of your university email before the @.</p>
          </header>
          <div>
            <label htmlFor="register-username">University username</label>
            <div className={styles.suffixField}>
              <input
                id="register-username"
                name="username"
                type="text"
                autoComplete="username"
                pattern="[A-Za-z0-9._]+"
                title="Letters, numbers, dots and underscores only"
                defaultValue={username}
                required
              />
              <span aria-hidden="true">{UNIVERSITY_DOMAIN}</span>
            </div>
          </div>
          {feedback}
          <button type="submit" disabled={isSubmitting}>
            {isSubmitting ? "Sending…" : "Send code"}
          </button>
        </form>
      )}

      {step === "code" && (
        <form className={formStyles.form} onSubmit={handleCode}>
          <header className={formStyles.heading}>
            <h2>Check your email</h2>
            <p>We sent a 6-digit code to {email}. It expires in 10 minutes.</p>
          </header>
          <div>
            <label htmlFor="register-code">Verification code</label>
            <input
              id="register-code"
              name="code"
              className={styles.codeInput}
              type="text"
              inputMode="numeric"
              autoComplete="one-time-code"
              pattern="[0-9]{6}"
              maxLength={6}
              title="The 6-digit code from the email"
              required
            />
          </div>
          {feedback}
          <button type="submit" disabled={isSubmitting}>
            {isSubmitting ? "Checking…" : "Verify"}
          </button>
          <div className={styles.secondaryActions}>
            <button type="button" className={styles.textButton} onClick={handleResend}>
              Send a new code
            </button>
            <button
              type="button"
              className={styles.textButton}
              onClick={() => {
                setError("");
                setStep("username");
              }}
            >
              Change username
            </button>
          </div>
        </form>
      )}

      {step === "password" && (
        <form className={formStyles.form} onSubmit={handlePassword}>
          <header className={formStyles.heading}>
            <h2>Create a password</h2>
            <p>{email} is verified. You will use this password to sign in.</p>
          </header>
          <div>
            <label htmlFor="register-password">Password</label>
            <input
              id="register-password"
              name="password"
              type="password"
              autoComplete="new-password"
              minLength={8}
              maxLength={72}
              aria-describedby="register-password-rule"
              required
            />
            <p id="register-password-rule" className={styles.hint}>
              At least 8 characters.
            </p>
          </div>
          <div>
            <label htmlFor="register-confirm">Confirm password</label>
            <input
              id="register-confirm"
              name="confirm"
              type="password"
              autoComplete="new-password"
              required
            />
          </div>
          {feedback}
          <button type="submit" disabled={isSubmitting}>
            {isSubmitting ? "Creating account…" : "Create account"}
          </button>
        </form>
      )}

      <p className={styles.switchLink}>
        Already have an account? <Link href="/">Sign in</Link>
      </p>
    </div>
  );
}
