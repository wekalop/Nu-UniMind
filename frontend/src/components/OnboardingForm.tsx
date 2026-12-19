"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, useSyncExternalStore } from "react";

import { ApiError } from "@/lib/api";
import {
  getOnboardingCurriculum,
  listFaculties,
  listPrograms,
  type Course,
  type Faculty,
  type Program,
} from "@/lib/catalog";
import { saveRecord } from "@/lib/record";
import { getAccessToken, SESSION_CHANGE_EVENT } from "@/lib/session";
import formStyles from "./LoginForm.module.css";
import registerStyles from "./RegisterForm.module.css";
import styles from "./OnboardingForm.module.css";
import TranscriptReview from "./TranscriptReview";

type Step = "faculty" | "program" | "transcript";

const GRADES = ["A+", "A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D+", "D", "F", "P"];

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
  if (error instanceof ApiError) return error.message;
  if (error instanceof TypeError) return "Unable to reach UniMind. Please try again.";
  return "Something went wrong. Please try again.";
}

// Onboarding after profile setup: faculty, curriculum, and transcript upload.
export default function OnboardingForm() {
  const router = useRouter();
  const token = useSyncExternalStore(subscribe, getAccessToken, () => null);
  const [step, setStep] = useState<Step>("faculty");
  const [faculties, setFaculties] = useState<Faculty[]>([]);
  const [programs, setPrograms] = useState<Program[]>([]);
  const [courses, setCourses] = useState<Course[]>([]);
  const [faculty, setFaculty] = useState<Faculty | null>(null);
  const [program, setProgram] = useState<Program | null>(null);
  const [version, setVersion] = useState("");
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState("");

  // Signed-out visitors go to sign in; everyone else starts with the faculties.
  useEffect(() => {
    if (!getAccessToken()) {
      router.replace("/");
      return;
    }
    listFaculties().then(setFaculties).catch((caught) => setError(errorMessage(caught)));
  }, [router, token]);

  // Run one API call with the busy flag and error message handled.
  async function run(action: () => Promise<void>) {
    setIsBusy(true);
    setError("");
    try {
      await action();
    } catch (caught: unknown) {
      setError(errorMessage(caught));
    } finally {
      setIsBusy(false);
    }
  }

  // Step 1 → 2: load the majors of the chosen faculty.
  function chooseFaculty(chosen: Faculty) {
    run(async () => {
      setPrograms(await listPrograms(chosen.id));
      setFaculty(chosen);
      setProgram(null);
      setStep("program");
    });
  }

  // Step 2 → 3: load the courses of the chosen curriculum.
  function confirmProgram() {
    if (!program) return;
    run(async () => {
      const curriculum = await getOnboardingCurriculum(program.id);
      setVersion(curriculum.version);
      setCourses(curriculum.courses);
      setStep("transcript");
    });
  }

  async function applySample() {
    if (!faculty || !program) return;
    const year = /^\d{4}$/.test(version) ? Number(version) : new Date().getFullYear() - 1;
    const sample = courses
      .filter((course) => course.credits > 0 && !course.prerequisites?.length)
      .filter((course) => /\s[01]\d\d$/.test(course.code))
      .slice(0, 6)
      .map((course) => ({
        code: course.code,
        term: `Fall ${year}`,
        status: "completed" as const,
        grade: "B+" as const,
      }));
    await saveRecord({
      faculty_id: faculty.id,
      program_id: program.id,
      curriculum_version: version,
      source: "sample",
      courses: sample,
    });
  }

  if (!token) {
    return null;
  }

  if (step === "transcript" && program) {
    return (
      <TranscriptReview
        program={program}
        version={version}
        courses={courses}
        grades={GRADES}
        onBack={() => setStep("program")}
        onUseSample={applySample}
        onDone={() => router.replace("/chat")}
      />
    );
  }

  return (
    <section className={formStyles.form}>
      <p className={registerStyles.stepLabel}>
        Last step · {step === "faculty" ? "1" : step === "program" ? "2" : "3"} of 3
      </p>

      {step === "faculty" && (
        <>
          <header className={formStyles.heading}>
            <h2>Set up your record</h2>
            <p>Pick your faculty. UniMind uses your record to answer questions about your studies.</p>
          </header>
          <div className={styles.options}>
            {faculties.map((item) => (
              <button
                key={item.id}
                type="button"
                className={styles.option}
                onClick={() => chooseFaculty(item)}
                disabled={isBusy}
              >
                {item.name}
              </button>
            ))}
            {!faculties.length && !error && <p className={formStyles.status}>Loading faculties…</p>}
          </div>
        </>
      )}

      {step === "program" && faculty && (
        <>
          <header className={formStyles.heading}>
            <h2>Choose your major</h2>
            <p>{faculty.name}</p>
          </header>
          <div className={styles.options} role="radiogroup" aria-label="Major">
            {programs.map((item) => (
              <button
                key={item.id}
                type="button"
                role="radio"
                aria-checked={program?.id === item.id}
                className={`${styles.option} ${program?.id === item.id ? styles.selected : ""}`}
                onClick={() => setProgram(item)}
                disabled={isBusy}
              >
                {item.name}
                <span>{item.total_credits} credit hours</span>
              </button>
            ))}
            {!programs.length && <p className={formStyles.status}>No majors in this faculty yet.</p>}
          </div>
          <p className={formStyles.status}>Your NU student ID determines your curriculum.</p>
          <button type="button" onClick={confirmProgram} disabled={!program || isBusy}>
            {isBusy ? "Loading courses…" : "Continue"}
          </button>
          <button
            type="button"
            className={registerStyles.textButton}
            onClick={() => setStep("faculty")}
          >
            Back to faculties
          </button>
        </>
      )}

      {error && <p className={formStyles.error} role="alert">{error}</p>}

      <button
        type="button"
        className={registerStyles.textButton}
        onClick={() => router.replace("/chat")}
      >
        Skip for now
      </button>
    </section>
  );
}
