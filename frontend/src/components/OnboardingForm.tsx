"use client";

import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState, useSyncExternalStore, type FormEvent } from "react";

import { ApiError } from "@/lib/api";
import {
  listCourses,
  listFaculties,
  listPrograms,
  type Course,
  type Faculty,
  type Program,
} from "@/lib/catalog";
import { saveRecord, type RecordCourse } from "@/lib/record";
import { getAccessToken, SESSION_CHANGE_EVENT } from "@/lib/session";
import formStyles from "./LoginForm.module.css";
import registerStyles from "./RegisterForm.module.css";
import styles from "./OnboardingForm.module.css";
import TranscriptReview from "./TranscriptReview";

type Step = "faculty" | "program" | "courses" | "transcript";

// What the student picked for one course: the term and the result ("IP" = in progress,
// "W" = withdrawn, anything else is the grade of a completed course).
type Choice = { term: string; result: string };

const GRADES = ["A+", "A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D+", "D", "F", "P"];
const SEASONS = ["Spring", "Summer", "Fall"];

// Re-render when the token changes (sign in or sign out in another tab).
function subscribe(callback: () => void) {
  window.addEventListener("storage", callback);
  window.addEventListener(SESSION_CHANGE_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(SESSION_CHANGE_EVENT, callback);
  };
}

// Every term from the curriculum's first year until today, newest first.
function termsSince(version: string): string[] {
  const now = new Date();
  const first = Number.parseInt(version, 10) || now.getFullYear();
  const terms: string[] = [];
  for (let year = now.getFullYear(); year >= first; year -= 1) {
    for (const season of [...SEASONS].reverse()) {
      const starts = { Spring: 1, Summer: 6, Fall: 9 }[season] ?? 1;
      if (year === now.getFullYear() && starts > now.getMonth() + 1) continue;
      terms.push(`${season} ${year}`);
    }
  }
  return terms;
}

// The API shape of one picked course.
function toRecordCourse(code: string, choice: Choice): RecordCourse {
  if (choice.result === "IP") return { code, term: choice.term, status: "in_progress" };
  if (choice.result === "W") return { code, term: choice.term, status: "withdrawn" };
  return {
    code,
    term: choice.term,
    status: "completed",
    grade: choice.result as RecordCourse["grade"],
  };
}

// Turn an API error into a sentence for the student.
function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof TypeError) return "Unable to reach UniMind. Please try again.";
  return "Something went wrong. Please try again.";
}

// Onboarding after the profile step: faculty, then major and curriculum, then the courses the
// student took with term and result. A sample record or skipping are also allowed.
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
  const [picked, setPicked] = useState<Record<string, Choice>>({});
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState("");

  const terms = useMemo(() => termsSince(version), [version]);
  const groups = useMemo(() => {
    const byGroup = new Map<string, Course[]>();
    for (const course of courses) {
      const name = course.requirement ?? "Other courses";
      byGroup.set(name, [...(byGroup.get(name) ?? []), course]);
    }
    return [...byGroup.entries()];
  }, [courses]);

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

  // Pick a major; its newest curriculum version is selected first.
  function chooseProgram(chosen: Program) {
    setProgram(chosen);
    setVersion(chosen.curriculum_versions[0] ?? "");
  }

  // Step 2 → 3: load the courses of the chosen curriculum.
  function confirmProgram() {
    if (!program || !version) return;
    run(async () => {
      setCourses(await listCourses(program.id, version));
      setPicked({});
      setStep("courses");
    });
  }

  // Tick or untick a course. A newly ticked course starts as in progress this term.
  function toggleCourse(code: string) {
    setPicked((current) => {
      const next = { ...current };
      if (next[code]) delete next[code];
      else next[code] = { term: terms[0], result: "IP" };
      return next;
    });
  }

  // Change the term or result of a ticked course.
  function updateCourse(code: string, change: Partial<Choice>) {
    setPicked((current) => ({ ...current, [code]: { ...current[code], ...change } }));
  }

  // Save the record (the student's own or a sample), then open the chat.
  function save(source: "self" | "sample", chosen: RecordCourse[]) {
    if (!faculty || !program) return;
    run(async () => {
      await saveRecord({
        faculty_id: faculty.id,
        program_id: program.id,
        curriculum_version: version,
        source,
        courses: chosen,
      });
      router.replace("/chat");
    });
  }

  // Save what the student ticked.
  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    save(
      "self",
      Object.entries(picked).map(([code, choice]) => toRecordCourse(code, choice)),
    );
  }

  // A sample record: up to six 100-level courses with no prerequisites, passed with B+ in the
  // curriculum's first Fall term. A placeholder until the shared sample records exist.
  function applySample() {
    const firstTerm = terms.includes(`Fall ${version}`) ? `Fall ${version}` : terms[terms.length - 1];
    const sample = courses
      .filter((course) => course.credits > 0 && !course.prerequisites?.length)
      .filter((course) => /\s[01]\d\d$/.test(course.code))
      .slice(0, 6)
      .map((course) => toRecordCourse(course.code, { term: firstTerm, result: "B+" }));
    save("sample", sample);
  }

  if (!token) {
    return null;
  }

  const pickedCount = Object.keys(picked).length;

  if (step === "transcript" && program) {
    return (
      <TranscriptReview
        program={program}
        version={version}
        courses={courses}
        grades={GRADES}
        onBack={() => setStep("courses")}
        onDone={() => router.replace("/chat")}
      />
    );
  }

  return (
    <form className={formStyles.form} method="post" onSubmit={handleSubmit}>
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
                onClick={() => chooseProgram(item)}
              >
                {item.name}
                <span>{item.total_credits} credit hours</span>
              </button>
            ))}
            {!programs.length && <p className={formStyles.status}>No majors in this faculty yet.</p>}
          </div>
          {program && (
            <div>
              <label htmlFor="onboarding-version">Curriculum version</label>
              <select
                id="onboarding-version"
                className={styles.select}
                value={version}
                onChange={(event) => setVersion(event.target.value)}
              >
                {program.curriculum_versions.map((item) => (
                  <option key={item} value={item}>
                    {item} curriculum
                  </option>
                ))}
              </select>
            </div>
          )}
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

      {step === "courses" && program && (
        <>
          <header className={formStyles.heading}>
            <h2>Which courses have you taken?</h2>
            <p>{program.name} · {version} curriculum</p>
          </header>
          <div className={styles.options}>
            <button type="button" className={styles.option} disabled={isBusy}
              onClick={() => { setError(""); setStep("transcript"); }}>
              Upload a transcript
              <span>Review a term’s grades from your university PDF before saving.</span>
            </button>
          </div>
          <p className={formStyles.status}>
            Or select your courses below and enter each term and grade manually.
          </p>
          <div className={styles.courseList}>
            {groups.map(([group, items]) => (
              <fieldset key={group} className={styles.group}>
                <legend>{group}</legend>
                {items.map((course) => {
                  const choice = picked[course.code];
                  return (
                    <div key={course.code} className={styles.course}>
                      <label className={styles.courseName}>
                        <input
                          type="checkbox"
                          checked={Boolean(choice)}
                          onChange={() => toggleCourse(course.code)}
                        />
                        <span>
                          <code>{course.code}</code> {course.title}
                          <small>
                            {course.credits} cr
                            {course.prerequisites?.length
                              ? ` · needs ${course.prerequisites.join(", ")}`
                              : ""}
                          </small>
                        </span>
                      </label>
                      {choice && (
                        <div className={styles.courseChoice}>
                          <select
                            className={styles.select}
                            aria-label={`Term for ${course.code}`}
                            value={choice.term}
                            onChange={(event) => updateCourse(course.code, { term: event.target.value })}
                          >
                            {terms.map((term) => (
                              <option key={term} value={term}>{term}</option>
                            ))}
                          </select>
                          <select
                            className={styles.select}
                            aria-label={`Result for ${course.code}`}
                            value={choice.result}
                            onChange={(event) => updateCourse(course.code, { result: event.target.value })}
                          >
                            <option value="IP">In progress</option>
                            <option value="W">Withdrawn</option>
                            {GRADES.map((grade) => (
                              <option key={grade} value={grade}>Grade {grade}</option>
                            ))}
                          </select>
                        </div>
                      )}
                    </div>
                  );
                })}
              </fieldset>
            ))}
          </div>
          {error && <p className={formStyles.error} role="alert">{error}</p>}
          <button type="submit" disabled={isBusy}>
            {isBusy ? "Saving…" : `Save my record (${pickedCount} ${pickedCount === 1 ? "course" : "courses"})`}
          </button>
          <div className={registerStyles.secondaryActions}>
            <button type="button" className={registerStyles.textButton} onClick={() => setStep("program")}>
              Back
            </button>
            <button type="button" className={registerStyles.textButton} onClick={applySample} disabled={isBusy}>
              Use a sample record
            </button>
          </div>
        </>
      )}

      {step !== "courses" && error && <p className={formStyles.error} role="alert">{error}</p>}

      <button
        type="button"
        className={registerStyles.textButton}
        onClick={() => router.replace("/chat")}
      >
        Skip for now
      </button>
    </form>
  );
}
