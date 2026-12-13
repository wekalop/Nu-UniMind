"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { ApiError } from "@/lib/api";
import {
  clearAdminToken,
  createStudent,
  deleteStudent,
  getAdminToken,
  listStudents,
  type AdminStudent,
} from "@/lib/admin";

import styles from "../admin.module.css";

const EMPTY_FORM = { email: "", name: "", studentNo: "", password: "" };

// How the record source reads in the table.
function recordLabel(source: string | null | undefined): string {
  if (source === "self") return "Own record";
  if (source === "sample") return "Sample record";
  return "Not added";
}

// "13 Dec 2026"
function shortDate(value: string): string {
  return new Date(value).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

// The message to show for a failed request. The registration wording ("Sign in instead") does
// not fit an admin adding someone else, so a taken email gets its own message.
function errorText(error: unknown): string {
  if (!(error instanceof ApiError)) return "Something went wrong. Try again.";
  if (error.code === "already_registered")
    return "This email already has an account.";
  return error.message;
}

// /admin: list, add and delete student accounts. Only admins see it; anyone else is sent away.
export default function AdminStudentsPage() {
  const router = useRouter();

  const [students, setStudents] = useState<AdminStudent[] | null>(null);
  const [loadError, setLoadError] = useState("");
  const [form, setForm] = useState(EMPTY_FORM);
  const [formError, setFormError] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [confirmingId, setConfirmingId] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  // A missing, expired or refused admin token sends the admin back to sign in.
  function sendToSignIn(error: unknown): boolean {
    if (!(error instanceof ApiError) || ![401, 403].includes(error.status)) {
      return false;
    }
    clearAdminToken();
    router.replace("/admin/login");
    return true;
  }

  // Load the students. Without an admin token, go to the admin sign-in page.
  useEffect(() => {
    if (!getAdminToken()) {
      router.replace("/admin/login");
      return;
    }
    listStudents()
      .then(setStudents)
      .catch((error: unknown) => {
        if (error instanceof ApiError && [401, 403].includes(error.status)) {
          clearAdminToken();
          router.replace("/admin/login");
        } else {
          setLoadError(errorText(error));
        }
      });
  }, [router]);

  // Add the student from the form, then put them at the top of the list.
  async function handleAdd(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError("");
    setIsSaving(true);
    try {
      const student = await createStudent({
        email: form.email.trim(),
        name: form.name.trim(),
        student_no: form.studentNo.trim() || null,
        password: form.password,
      });
      setStudents((current) => [student, ...(current ?? [])]);
      setForm(EMPTY_FORM);
    } catch (error) {
      if (sendToSignIn(error)) return;
      setFormError(
        error instanceof ApiError && error.status === 422
          ? "Check the fields: a @nu.edu.eg email, a name and an ID of 4 to 12 digits."
          : errorText(error),
      );
    } finally {
      setIsSaving(false);
    }
  }

  // Delete the confirmed student and drop them from the list.
  async function handleDelete(id: number) {
    setDeletingId(id);
    setLoadError("");
    try {
      await deleteStudent(id);
      setStudents(
        (current) => current?.filter((student) => student.id !== id) ?? null,
      );
    } catch (error) {
      if (sendToSignIn(error)) return;
      setLoadError(errorText(error));
    } finally {
      setDeletingId(null);
      setConfirmingId(null);
    }
  }

  if (students === null) {
    return (
      <p className={styles.status} role="status">
        {loadError || "Checking access…"}
      </p>
    );
  }

  return (
    <>
      <header className={styles.header}>
        <div>
          <h1>Students</h1>
          <p>Every account that can sign in to UniMind.</p>
        </div>
        <span className={styles.count}>{students.length} accounts</span>
      </header>

      <section className={styles.card} aria-labelledby="add-student-heading">
        <h2 id="add-student-heading">Add student</h2>
        <form className={styles.form} onSubmit={handleAdd}>
          <label>
            University email
            <input
              type="email"
              required
              placeholder="h.medhat2446@nu.edu.eg"
              pattern="[A-Za-z0-9._]+@nu\.edu\.eg"
              title="A university email ending in @nu.edu.eg"
              value={form.email}
              onChange={(event) =>
                setForm({ ...form, email: event.target.value })
              }
            />
          </label>
          <label>
            Full name
            <input
              required
              minLength={2}
              maxLength={150}
              value={form.name}
              onChange={(event) =>
                setForm({ ...form, name: event.target.value })
              }
            />
          </label>
          <label>
            Student ID
            <input
              inputMode="numeric"
              placeholder="Optional"
              pattern="\d{4,12}"
              title="4 to 12 digits"
              value={form.studentNo}
              onChange={(event) =>
                setForm({ ...form, studentNo: event.target.value })
              }
            />
          </label>
          <label>
            Password
            <input
              type="password"
              required
              minLength={8}
              maxLength={72}
              autoComplete="new-password"
              value={form.password}
              onChange={(event) =>
                setForm({ ...form, password: event.target.value })
              }
            />
          </label>
          <p className={styles.hint}>
            At least 8 characters with an uppercase letter, a number and a
            special character.
          </p>
          <button type="submit" className={styles.primary} disabled={isSaving}>
            {isSaving ? "Adding…" : "Add student"}
          </button>
          {formError && (
            <p className={styles.error} role="alert">
              {formError}
            </p>
          )}
        </form>
      </section>

      <section className={styles.card} aria-label="Student accounts">
        {loadError && (
          <p className={styles.error} role="alert">
            {loadError}
          </p>
        )}
        <div className={styles.tableWrap}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th>Email</th>
                <th>Name</th>
                <th>Student ID</th>
                <th>Record</th>
                <th>Created</th>
                <th>
                  <span className={styles.visuallyHidden}>Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {students.map((student) => {
                return (
                  <tr key={student.id}>
                    <td>{student.email}</td>
                    <td>{student.name ?? "—"}</td>
                    <td className="mono">{student.student_no ?? "—"}</td>
                    <td>
                      <span
                        className={
                          student.record_source === "sample"
                            ? styles.sampleBadge
                            : styles.badge
                        }
                      >
                        {recordLabel(student.record_source)}
                      </span>
                    </td>
                    <td>{shortDate(student.created_at)}</td>
                    <td>
                      <div className={styles.actions}>
                        {confirmingId === student.id ? (
                          <>
                            <span className={styles.confirmText}>
                              Delete this account?
                            </span>
                            <button
                              type="button"
                              className={styles.danger}
                              disabled={deletingId === student.id}
                              onClick={() => handleDelete(student.id)}
                            >
                              {deletingId === student.id
                                ? "Deleting…"
                                : "Yes, delete"}
                            </button>
                            <button
                              type="button"
                              className={styles.secondary}
                              onClick={() => setConfirmingId(null)}
                            >
                              Cancel
                            </button>
                          </>
                        ) : (
                          <button
                            type="button"
                            className={styles.secondary}
                            aria-label={`Delete ${student.email}`}
                            onClick={() => setConfirmingId(student.id)}
                          >
                            Delete
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
