"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";

import { ApiError } from "@/lib/api";
import {
  getPlan,
  nextTerm,
  termKey,
  whatIf,
  type PlanTerm,
  type StudyPlan,
  type WhatIfChange,
  type WhatIfResult,
} from "@/lib/academics";
import { getAccessToken } from "@/lib/session";
import AcademicsShell from "./AcademicsShell";
import styles from "./academics.module.css";

type Kind = WhatIfChange["kind"];

const KIND_LABELS: Record<Kind, string> = {
  postpone: "Postpone a course",
  drop: "Drop a current course",
  add_summer: "Add a summer term",
};

// The words for one change, as shown in the list of changes.
function describe(change: WhatIfChange): string {
  if (change.kind === "add_summer") return `Take ${change.term}`;
  return `${change.kind === "drop" ? "Drop" : "Postpone"} ${change.code}`;
}

// The courses of one term, as a set of names, to tell which terms a change moved.
function courseNames(term: PlanTerm | undefined): string {
  return (term?.courses ?? []).map((c) => c.code ?? c.title).sort().join("|");
}

// One term's cell in the plan table.
function TermCell({ term, changed }: { term: PlanTerm | undefined; changed?: boolean }) {
  return (
    <td className={changed ? styles.changedCell : undefined}>
      <p className={styles.cellCredits}>
        {term ? `${term.credits} credits${term.status === "current" ? " · now" : ""}` : "No courses"}
        {changed && <span className={styles.visuallyHidden}> (changed)</span>}
      </p>
      <ul>
        {term?.courses.map((course, index) => (
          <li key={`${course.code ?? course.title}-${index}`} title={course.title}>
            {course.code ? <span className={styles.code}>{course.code}</span> : course.title}
          </li>
        ))}
      </ul>
    </td>
  );
}

// The plan, and the what-if plan when there is one, term by term.
function PlanTable({ plan, scenario }: { plan: StudyPlan; scenario: StudyPlan | null }) {
  const terms = [...new Set([...plan.terms, ...(scenario?.terms ?? [])].map((t) => t.term))].sort(
    (a, b) => termKey(a) - termKey(b),
  );
  const byTerm = (source: StudyPlan) => new Map(source.terms.map((t) => [t.term, t]));
  const baseline = byTerm(plan);
  const changed = scenario ? byTerm(scenario) : null;

  return (
    <div className={styles.tableScroll}>
      <table className={styles.planTable}>
        <thead>
          <tr>
            <td />
            {terms.map((term) => (
              <th key={term} scope="col">
                {term}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">{changed ? "Current plan" : "Your plan"}</th>
            {terms.map((term) => (
              <TermCell key={term} term={baseline.get(term)} />
            ))}
          </tr>
          {changed && (
            <tr>
              <th scope="row">This what-if</th>
              {terms.map((term) => (
                <TermCell
                  key={term}
                  term={changed.get(term)}
                  changed={courseNames(changed.get(term)) !== courseNames(baseline.get(term))}
                />
              ))}
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}

// The headline for a what-if: when the student graduates and whether it moved.
function ResultCard({ result }: { result: WhatIfResult }) {
  const { baseline, scenario, graduation_change: change } = result;
  if (!scenario.graduation_term) {
    return (
      <div className={`${styles.resultCard} ${styles.resultLater}`}>
        <p className={styles.resultLabel}>Can&apos;t place every course</p>
        <h2>UniMind can&apos;t find a graduation term for this plan.</h2>
        <p>Some courses can&apos;t be scheduled. They are listed under the plan.</p>
      </div>
    );
  }
  const headline =
    change === "same"
      ? `You still graduate in ${scenario.graduation_term}.`
      : `You would graduate in ${scenario.graduation_term}.`;
  const label = change === "later" ? "Later" : change === "earlier" ? "Earlier" : "No delay";
  return (
    <div className={`${styles.resultCard} ${change === "later" ? styles.resultLater : styles.resultGood}`}>
      <p className={styles.resultLabel}>{label}</p>
      <h2>{headline}</h2>
      {change !== "same" && baseline.graduation_term && (
        <p>Your current plan graduates in {baseline.graduation_term}.</p>
      )}
    </div>
  );
}

// /academics/what-if: the plan term by term, and changes to try on a copy of it.
export default function WhatIfPage() {
  const [plan, setPlan] = useState<StudyPlan | null>(null);
  const [loadError, setLoadError] = useState("");
  const [noRecord, setNoRecord] = useState(false);
  const [changes, setChanges] = useState<WhatIfChange[]>([]);
  const [result, setResult] = useState<WhatIfResult | null>(null);
  const [isTrying, setIsTrying] = useState(false);
  const [error, setError] = useState("");
  const [kind, setKind] = useState<Kind>("postpone");
  const [choice, setChoice] = useState("");

  // Load the plan without changes.
  useEffect(() => {
    if (!getAccessToken()) return;
    let cancelled = false;
    getPlan()
      .then((loaded) => !cancelled && setPlan(loaded))
      .catch((caught: unknown) => {
        if (cancelled) return;
        if (caught instanceof ApiError && caught.status === 404) setNoRecord(true);
        else if (!(caught instanceof ApiError && caught.status === 401)) {
          setLoadError("Unable to load your plan. Please refresh the page to try again.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // The choices for the selected kind of change: planned or current courses, or summers.
  const current = plan?.terms.filter((t) => t.status === "current") ?? [];
  const planned = plan?.terms.filter((t) => t.status === "planned") ?? [];
  let options: string[] = [];
  if (kind === "drop") {
    options = current.flatMap((t) => t.courses.flatMap((c) => (c.code ? [c.code] : [])));
  } else if (kind === "postpone") {
    options = planned.flatMap((t) => t.courses.flatMap((c) => (c.code ? [c.code] : [])));
  } else if (plan?.terms.length) {
    let term = plan.terms[0].term;
    const last = termKey(plan.graduation_term ?? plan.terms[plan.terms.length - 1].term);
    while (termKey(term) <= last) {
      if (term.startsWith("Summer") && plan.terms[0].term !== term) options.push(term);
      term = nextTerm(term);
    }
  }
  const taken = new Set(changes.map(describe));
  options = options.filter(
    (option) => !taken.has(describe({ kind, code: option, term: option })),
  );
  const selected = options.includes(choice) ? choice : options[0] ?? "";

  // Run the what-if for a list of changes, or go back to the plan when there are none.
  async function tryChanges(next: WhatIfChange[]) {
    setError("");
    if (!next.length) {
      setChanges([]);
      setResult(null);
      return;
    }
    setIsTrying(true);
    try {
      setResult(await whatIf(next));
      setChanges(next);
    } catch (caught: unknown) {
      if (caught instanceof ApiError && caught.status === 422) setError(caught.message);
      else if (!(caught instanceof ApiError && caught.status === 401)) {
        setError("Unable to try this change. Please try again.");
      }
    } finally {
      setIsTrying(false);
    }
  }

  // Add the change from the form to the list and show the result.
  function handleAdd(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected || isTrying) return;
    const change: WhatIfChange =
      kind === "add_summer" ? { kind, term: selected } : { kind, code: selected };
    tryChanges([...changes, change]);
  }

  return (
    <AcademicsShell tab="what-if">
      {!plan && !loadError && !noRecord && (
        <p className={styles.status} role="status">
          Loading your plan…
        </p>
      )}

      {noRecord && (
        <section className={styles.empty}>
          <h2>Set up your record first</h2>
          <p>Your plan is built from the courses you still need.</p>
          <Link href="/onboarding" className={styles.primaryLink}>
            Set up your record
          </Link>
        </section>
      )}

      {loadError && (
        <p className={styles.errorBox} role="alert">
          {loadError}
        </p>
      )}

      {plan && (
        <>
          <section className={styles.panel} aria-labelledby="try-heading">
            <h2 id="try-heading">Try a change</h2>
            <form className={styles.changeForm} onSubmit={handleAdd}>
              <div className={styles.field}>
                <label htmlFor="what-if-kind">Change</label>
                <select
                  id="what-if-kind"
                  value={kind}
                  onChange={(event) => setKind(event.target.value as Kind)}
                >
                  {(Object.keys(KIND_LABELS) as Kind[]).map((value) => (
                    <option key={value} value={value}>
                      {KIND_LABELS[value]}
                    </option>
                  ))}
                </select>
              </div>
              <div className={styles.field}>
                <label htmlFor="what-if-choice">{kind === "add_summer" ? "Summer" : "Course"}</label>
                <select
                  id="what-if-choice"
                  value={selected}
                  onChange={(event) => setChoice(event.target.value)}
                  disabled={!options.length}
                >
                  {!options.length && <option value="">Nothing to choose</option>}
                  {options.map((option) => (
                    <option key={option} value={option}>
                      {option}
                    </option>
                  ))}
                </select>
              </div>
              <button type="submit" className={styles.primaryButton} disabled={!selected || isTrying}>
                {isTrying ? "Working it out…" : "Add change"}
              </button>
            </form>

            {changes.length > 0 && (
              <ul className={styles.changeList} aria-label="Changes you are trying">
                {changes.map((change, index) => (
                  <li key={describe(change)}>
                    {describe(change)}
                    <button
                      type="button"
                      aria-label={`Remove: ${describe(change)}`}
                      disabled={isTrying}
                      onClick={() => tryChanges(changes.filter((_, i) => i !== index))}
                    >
                      ×
                    </button>
                  </li>
                ))}
              </ul>
            )}

            {error && (
              <p className={styles.formError} role="alert">
                {error}
              </p>
            )}
          </section>

          <section aria-live="polite" className={styles.resultArea}>
            {result ? (
              <ResultCard result={result} />
            ) : (
              <div className={`${styles.resultCard} ${styles.resultNeutral}`}>
                <p className={styles.resultLabel}>Your plan</p>
                <h2>
                  {plan.graduation_term
                    ? `You graduate in ${plan.graduation_term}.`
                    : "UniMind can't find a graduation term for your plan."}
                </h2>
                <p>Add a change above to see how it moves your graduation.</p>
              </div>
            )}
          </section>

          <section className={styles.panel} aria-labelledby="plan-heading">
            <div className={styles.panelHeading}>
              <h2 id="plan-heading">Your plan, term by term</h2>
              {result && (
                <p className={styles.changedKey}>
                  <span aria-hidden="true" />
                  Changed from your current plan
                </p>
              )}
            </div>

            <PlanTable plan={plan} scenario={result?.scenario ?? null} />

            {(result?.scenario ?? plan).unscheduled.length > 0 && (
              <p className={styles.formError}>
                Can&apos;t be placed:{" "}
                {(result?.scenario ?? plan).unscheduled.map((c) => c.code ?? c.title).join(", ")}.
                A prerequisite may be missing from your plan.
              </p>
            )}

            <div className={styles.assumptions}>
              <p>This plan assumes</p>
              <ul>
                {plan.assumptions.map((assumption) => (
                  <li key={assumption}>{assumption}</li>
                ))}
                <li>
                  At most {plan.max_credits} credits in a Fall or Spring term and {plan.summer_max_credits}{" "}
                  in a summer ({plan.source.document} {plan.source.version}).
                </li>
              </ul>
            </div>

            <p className={styles.muted}>Your record and current plan stay unchanged.</p>
          </section>
        </>
      )}
    </AcademicsShell>
  );
}
