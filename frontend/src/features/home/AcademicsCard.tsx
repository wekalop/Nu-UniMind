"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { getAudit, getPlan, type GraduationAudit, type StudyPlan } from "@/lib/academics";
import { ApiError } from "@/lib/api";
import styles from "./home.module.css";

type Load =
  | { state: "loading" }
  | { state: "ready"; audit: GraduationAudit; plan: StudyPlan }
  | { state: "no-record" }
  | { state: "error" };

// The student's next step: the next planned term, or what is left when no term is planned.
function nextStep(plan: StudyPlan): string {
  const next = plan.terms.find((term) => term.status === "planned");
  if (next) {
    const names = next.courses.map((course) => course.code ?? course.title);
    const more = names.length > 3 ? ` and ${names.length - 3} more` : "";
    return `Plan ${next.term}: ${names.slice(0, 3).join(", ")}${more} (${next.credits} credits)`;
  }
  if (plan.unscheduled?.length) return "Some remaining courses can't be planned yet. Check your audit";
  if (plan.terms.length) return "Finish the courses you are taking now";
  return "No courses left to plan. Check your audit before you apply to graduate";
}

// Degree progress, GPA and next step, from the graduation audit and the study plan.
export default function AcademicsCard() {
  const [load, setLoad] = useState<Load>({ state: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    Promise.all([getAudit(), getPlan()])
      .then(([audit, plan]) => !cancelled && setLoad({ state: "ready", audit, plan }))
      .catch((error: unknown) => {
        if (cancelled) return;
        const noRecord = error instanceof ApiError && error.status === 404;
        setLoad({ state: noRecord ? "no-record" : "error" });
      });
    return () => {
      cancelled = true;
    };
  }, [attempt]);

  return (
    <section className={styles.card} aria-labelledby="academics-heading">
      <h2 id="academics-heading">My Academics</h2>

      {load.state === "loading" && <p role="status">Loading your progress…</p>}

      {load.state === "no-record" && (
        <>
          <p>Add your courses and grades to see your progress, GPA and next step.</p>
          <Link href="/onboarding" className={styles.cardLink}>
            Set up your record
          </Link>
        </>
      )}

      {load.state === "error" && (
        <div role="alert">
          <p>Unable to load your progress.</p>
          <button
            type="button"
            className={styles.cardLink}
            onClick={() => {
              setLoad({ state: "loading" });
              setAttempt((n) => n + 1);
            }}
          >
            Try again
          </button>
        </div>
      )}

      {load.state === "ready" && <Progress audit={load.audit} plan={load.plan} />}
    </section>
  );
}

// The card's numbers once the audit and plan are loaded.
function Progress({ audit, plan }: { audit: GraduationAudit; plan: StudyPlan }) {
  const { earned_credits: earned, required_credits: required } = audit.credits;
  const { gpa, minimum, meets_minimum: meetsMinimum } = audit.gpa;

  return (
    <>
      <dl className={styles.facts}>
        <div>
          <dt>Degree progress</dt>
          <dd>
            {earned} <span>of {required} credits</span>
          </dd>
        </div>
        <div>
          <dt>Cumulative GPA</dt>
          <dd>{gpa?.toFixed(2) ?? "–"}</dd>
          {meetsMinimum === false && (
            <dd className={styles.warning}>Below the {minimum.toFixed(2)} minimum</dd>
          )}
        </div>
      </dl>
      <progress
        className={styles.progress}
        value={Math.min(earned, required)}
        max={required}
        aria-label="Credits completed"
      />
      <p>
        <strong>Next step:</strong> {nextStep(plan)}.
      </p>
      <Link href="/academics" className={styles.cardLink}>
        Open my audit
      </Link>
    </>
  );
}
