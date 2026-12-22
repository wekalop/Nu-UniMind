"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import Icon from "@/components/Icon";
import {
  getAudit,
  getPlan,
  type GraduationAudit,
  type PlanTerm,
  type StudyPlan,
} from "@/lib/academics";
import { ApiError } from "@/lib/api";
import CardHeading from "./CardHeading";
import styles from "./home.module.css";

type Load =
  | { state: "loading" }
  | { state: "ready"; audit: GraduationAudit; plan: StudyPlan }
  | { state: "no-record" }
  | { state: "error" };

// Course names as "A, B and C", with the rest counted.
function listCourses(courses: PlanTerm["courses"]): string {
  const names = courses.slice(0, 2).map((course) => course.title);
  const more = courses.length - names.length;
  if (more > 0) return `${names.join(", ")} and ${more} more`;
  return names.join(" and ");
}

// The student's next step: finish this term, then the next planned one.
function nextStep(plan: StudyPlan): string {
  const current = plan.terms.find((term) => term.status === "current");
  const next = plan.terms.find((term) => term.status === "planned");
  if (next) {
    const take = `take ${listCourses(next.courses)} in ${next.term}`;
    return current ? `finish your courses this term, then ${take}.` : `${take}.`;
  }
  if (plan.unscheduled?.length) return "some courses can't be planned yet. Check your audit.";
  if (current) return "finish the courses you are taking now.";
  return "no courses left to plan. Check your audit before you apply to graduate.";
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
      <CardHeading
        id="academics-heading"
        icon="academics"
        title="My Academics"
        subtitle="Advising, graduation audit and what-if plans"
      />

      {load.state === "loading" && <p role="status">Loading your progress…</p>}

      {load.state === "no-record" && (
        <>
          <p>Add your courses and grades to see your progress, GPA and next step.</p>
          <Link href="/onboarding" className={styles.primary}>
            Set up your record
          </Link>
        </>
      )}

      {load.state === "error" && (
        <div role="alert">
          <p>Unable to load your progress.</p>
          <button
            type="button"
            className={styles.primary}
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
  const {
    earned_credits: earned,
    in_progress_credits: inProgress,
    required_credits: required,
  } = audit.credits;
  const { gpa, minimum, meets_minimum: meetsMinimum } = audit.gpa;
  const remaining = Math.max(0, required - earned - inProgress);
  const groupsLeft = audit.requirements.filter((group) => group.status !== "complete").length;

  // A share of the degree as a CSS width.
  const share = (credits: number) => `${required ? Math.min(100, (credits / required) * 100) : 0}%`;

  return (
    <>
      <div className={styles.degree}>
        <p className={styles.degreeTotal}>
          <span>Degree progress</span>
          <span>
            <strong>{earned}</strong> of {required} credits
          </span>
        </p>
        <div className={styles.bar} aria-hidden="true">
          <span className={styles.barDone} style={{ width: share(earned) }} />
          <span className={styles.barNow} style={{ width: share(inProgress) }} />
        </div>
        <ul className={styles.legend}>
          <li className={styles.legendDone}>Completed {earned}</li>
          <li className={styles.legendNow}>In progress {inProgress}</li>
          <li>Remaining {remaining}</li>
        </ul>
      </div>

      <dl className={styles.stats}>
        <div>
          <dt>Cumulative GPA</dt>
          <dd>{gpa?.toFixed(2) ?? "–"}</dd>
          {meetsMinimum === false && (
            <dd className={styles.warning}>Below the {minimum.toFixed(2)} minimum</dd>
          )}
        </div>
        <div>
          <dt>Requirements left</dt>
          <dd>
            {groupsLeft} {groupsLeft === 1 ? "group" : "groups"}
          </dd>
        </div>
      </dl>

      <div className={styles.nextStep}>
        <span className={styles.nextIcon}>
          <Icon name="arrow" size={13} />
        </span>
        <p>
          <strong>Next step:</strong> {nextStep(plan)}
        </p>
      </div>

      <div className={styles.actions}>
        <Link href="/academics" className={styles.primary}>
          Open graduation audit
        </Link>
        <Link href="/academics/what-if" className={styles.secondary}>
          Try a what-if plan
        </Link>
      </div>
    </>
  );
}
