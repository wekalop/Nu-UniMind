import { apiFetch } from "@/lib/api";
import type { components } from "@/lib/api-schema";

// Types below are generated from docs/openapi.json. Do not edit them by hand.

export type GraduationAudit = components["schemas"]["GraduationAudit"];
export type RequirementAudit = components["schemas"]["RequirementAudit"];
export type AuditCourse = components["schemas"]["AuditCourse"];
export type AuditStatus = RequirementAudit["status"];
export type StudyPlan = components["schemas"]["StudyPlan"];
export type PlanTerm = components["schemas"]["PlanTerm"];
export type WhatIfChange = components["schemas"]["WhatIfChange"];
export type WhatIfResult = components["schemas"]["WhatIfResult"];

// GET /me/audit: the signed-in student's graduation audit.
export async function getAudit(): Promise<GraduationAudit> {
  return apiFetch<GraduationAudit>("/me/audit");
}

// GET /me/plan: the remaining courses laid out term by term.
export async function getPlan(): Promise<StudyPlan> {
  return apiFetch<StudyPlan>("/me/plan");
}

// POST /me/plan/what-if: the plan with the changes applied, next to the plan without them.
export async function whatIf(changes: WhatIfChange[]): Promise<WhatIfResult> {
  return apiFetch<WhatIfResult>("/me/plan/what-if", {
    method: "POST",
    body: JSON.stringify({ changes }),
  });
}

const SEASONS = ["Spring", "Summer", "Fall"];

// Sort key for a term like "Fall 2027": by year, then Spring, Summer, Fall.
export function termKey(term: string): number {
  const [season, year] = term.split(" ");
  return Number(year) * 3 + SEASONS.indexOf(season);
}

// The term after this one: Spring, then Summer, then Fall, then the next Spring.
export function nextTerm(term: string): string {
  const [season, year] = term.split(" ");
  const index = SEASONS.indexOf(season);
  return `${SEASONS[(index + 1) % 3]} ${Number(year) + (index === 2 ? 1 : 0)}`;
}
