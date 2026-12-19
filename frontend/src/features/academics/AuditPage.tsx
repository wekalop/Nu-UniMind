"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { ApiError } from "@/lib/api";
import {
  getAudit,
  type AuditCourse,
  type GraduationAudit,
  type RequirementAudit,
} from "@/lib/academics";
import { getAccessToken } from "@/lib/session";
import AcademicsShell from "./AcademicsShell";
import StatusPill from "./StatusPill";
import styles from "./academics.module.css";

type Load =
  | { state: "loading" }
  | { state: "ready"; audit: GraduationAudit }
  | { state: "no-record" }
  | { state: "error"; message: string };

// A share of the required credits, as a CSS width capped at 100%.
function share(credits: number, required: number): string {
  return `${required ? Math.min(100, (credits / required) * 100) : 0}%`;
}

// Credits earned and in progress against what the group or degree needs.
function ProgressBar({ earned, inProgress, required }: Record<string, number>) {
  return (
    <span className={styles.bar} aria-hidden="true">
      <span className={styles.barEarned} style={{ width: share(earned, required) }} />
      <span className={styles.barProgress} style={{ width: share(inProgress, required) }} />
    </span>
  );
}

// One course line: code, title, and its grade, term or state.
function CourseLine({ course }: { course: AuditCourse }) {
  let detail = `${course.credits} cr`;
  if (course.state === "passed") detail = `${course.grade ?? "Passed"} · ${detail}`;
  if (course.state === "in_progress") detail = `In progress · ${detail}`;
  if (course.state === "failed") detail = `${course.grade ?? "F"}, retake needed · ${detail}`;
  return (
    <li className={styles.courseLine}>
      <span>
        <span className={styles.code}>{course.code}</span> {course.title}
      </span>
      <span className={`${styles.courseDetail} ${styles[course.state]}`}>{detail}</span>
    </li>
  );
}

// A titled list of courses, left out when empty.
function CourseGroup({ title, courses }: { title: string; courses: AuditCourse[] }) {
  if (!courses.length) return null;
  return (
    <div className={styles.courseGroup}>
      <h4>{title}</h4>
      <ul>
        {courses.map((course) => (
          <CourseLine key={course.code} course={course} />
        ))}
      </ul>
    </div>
  );
}

// One requirement group: its progress row, and its courses and elective choices when opened.
function RequirementRow({ group }: { group: RequirementAudit }) {
  const counted = group.courses.filter((c) => c.counted);
  const compulsory = new Set(group.electives.flatMap((e) => e.compulsory));
  const needed = counted.filter(
    (c) =>
      (c.state === "not_taken" || c.state === "failed") &&
      (c.elective === null || c.elective === undefined || compulsory.has(c.code)),
  );
  const summary = [`${group.earned_credits} of ${group.required_credits} credits`];
  if (group.in_progress_credits) summary.push(`${group.in_progress_credits} in progress`);
  if (needed.length) summary.push(`${needed.length} required ${needed.length === 1 ? "course" : "courses"} left`);

  return (
    <details className={`${styles.requirement} ${group.status === "unresolved" ? styles.flagged : ""}`}>
      <summary className={styles.requirementRow}>
        <span>
          <span className={styles.requirementName}>{group.name}</span>
          <span className={styles.requirementSummary}>
            {group.status === "unresolved"
              ? "Courses in your record that the catalog does not place in a requirement group"
              : summary.join(" · ")}
          </span>
        </span>
        <ProgressBar
          earned={group.earned_credits}
          inProgress={group.in_progress_credits}
          required={group.required_credits}
        />
        <StatusPill status={group.status} />
      </summary>

      <div className={styles.requirementBody}>
        <div className={styles.courseColumns}>
          <CourseGroup title="Passed" courses={counted.filter((c) => c.state === "passed")} />
          <CourseGroup title="In progress" courses={counted.filter((c) => c.state === "in_progress")} />
          <CourseGroup title="Still required" courses={needed} />
        </div>

        {group.electives.length > 0 && (
          <div className={styles.courseGroup}>
            <h4>Elective choices</h4>
            <ul>
              {group.electives.map((choice) => (
                <li key={choice.name} className={styles.courseLine}>
                  <span>
                    {choice.name}
                    {choice.track && <span className={styles.muted}> · {choice.track} track</span>}
                    <span className={styles.muted}>
                      {" · "}
                      {choice.required_courses != null
                        ? `${choice.earned_courses} of ${choice.required_courses} courses`
                        : `${choice.earned_credits} of ${choice.required_credits} credits`}
                      {choice.in_progress_credits > 0 && `, ${choice.in_progress_credits} in progress`}
                    </span>
                  </span>
                  <StatusPill status={choice.status} />
                </li>
              ))}
            </ul>
          </div>
        )}

        <CourseGroup
          title="Extra, not counted toward credits"
          courses={group.courses.filter((c) => !c.counted)}
        />

        <p className={styles.source}>
          Rule: {group.source.document} {group.source.version}
          {group.source.section && `, ${group.source.section}`}.
        </p>
      </div>
    </details>
  );
}

// /academics: the graduation audit, from the student's saved record.
export default function AuditPage() {
  const [load, setLoad] = useState<Load>({ state: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!getAccessToken()) return;
    let cancelled = false;
    getAudit()
      .then((audit) => !cancelled && setLoad({ state: "ready", audit }))
      .catch((error: unknown) => {
        if (cancelled) return;
        if (error instanceof ApiError && error.status === 404) setLoad({ state: "no-record" });
        else if (error instanceof ApiError && error.status === 401) return;
        else setLoad({ state: "error", message: "Unable to load your audit. Please try again." });
      });
    return () => {
      cancelled = true;
    };
  }, [attempt]);

  const audit = load.state === "ready" ? load.audit : null;
  const groups = audit?.requirements ?? [];
  const complete = groups.filter((g) => g.status === "complete").length;
  const remaining = audit
    ? Math.max(0, audit.credits.required_credits - audit.credits.earned_credits - audit.credits.in_progress_credits)
    : 0;

  return (
    <AcademicsShell tab="audit">
      {load.state === "loading" && (
        <p className={styles.status} role="status">
          Loading your audit…
        </p>
      )}

      {load.state === "no-record" && (
        <section className={styles.empty}>
          <h2>Set up your record first</h2>
          <p>The audit is built from your courses and grades.</p>
          <Link href="/onboarding" className={styles.primaryLink}>
            Set up your record
          </Link>
        </section>
      )}

      {load.state === "error" && (
        <div className={styles.errorBox} role="alert">
          <p>{load.message}</p>
          <button type="button" onClick={() => setAttempt((n) => n + 1)}>
            Try again
          </button>
        </div>
      )}

      {audit && (
        <>
          <section className={styles.summary} aria-label="Summary">
            <div className={styles.creditsCard}>
              <div className={styles.creditsTop}>
                <p>Credits toward {audit.credits.required_credits}</p>
                <p className={styles.bigNumber}>
                  {audit.credits.earned_credits} <span>completed</span>
                </p>
              </div>
              <ProgressBar
                earned={audit.credits.earned_credits}
                inProgress={audit.credits.in_progress_credits}
                required={audit.credits.required_credits}
              />
              <ul className={styles.legend}>
                <li>
                  <span className={styles.keyEarned} />
                  Completed {audit.credits.earned_credits}
                </li>
                <li>
                  <span className={styles.keyProgress} />
                  In progress {audit.credits.in_progress_credits}
                </li>
                <li>
                  <span className={styles.keyRemaining} />
                  Remaining {remaining}
                </li>
              </ul>
            </div>

            <div className={styles.card}>
              <p className={styles.cardLabel}>Cumulative GPA</p>
              <p className={styles.cardNumber}>{audit.gpa.gpa?.toFixed(2) ?? "–"}</p>
              <p className={audit.gpa.meets_minimum === false ? styles.warning : styles.good}>
                {audit.gpa.meets_minimum == null
                  ? "No graded courses yet"
                  : audit.gpa.meets_minimum
                    ? `Meets the ${audit.gpa.minimum.toFixed(2)} minimum`
                    : `Below the ${audit.gpa.minimum.toFixed(2)} minimum`}
              </p>
            </div>

            <div className={styles.card}>
              <p className={styles.cardLabel}>Requirements complete</p>
              <p className={styles.cardNumber}>
                {complete} <span>of {groups.length}</span>
              </p>
              <Link href="/academics/what-if">See when you graduate</Link>
            </div>
          </section>

          <section className={styles.section} aria-labelledby="requirements-heading">
            <h2 id="requirements-heading">Requirements</h2>
            <p className={styles.hint}>Open a requirement to see its courses.</p>
            <div className={styles.requirements}>
              {groups.map((group) => (
                <RequirementRow key={group.name} group={group} />
              ))}
            </div>
          </section>

          <p className={styles.notice}>
            This audit shows progress from the record you added, under the {audit.credits.source.document}{" "}
            {audit.credits.source.version}. Official graduation clearance comes from the university.
          </p>
        </>
      )}
    </AcademicsShell>
  );
}
