import { apiFetch } from "@/lib/api";
import type { components } from "@/lib/api-schema";

// Types below are generated from docs/openapi.json. Do not edit them by hand.

export type Faculty = components["schemas"]["Faculty"];
export type Program = components["schemas"]["Program"];
export type Course = components["schemas"]["Course"];
type OnboardingCurriculum = components["schemas"]["OnboardingCurriculum"];

export function getOnboardingCurriculum(programId: number): Promise<OnboardingCurriculum> {
  return apiFetch<OnboardingCurriculum>(`/catalog/programs/${programId}/onboarding-curriculum`);
}

// GET /catalog/faculties: every faculty.
export async function listFaculties(): Promise<Faculty[]> {
  return apiFetch<Faculty[]>("/catalog/faculties");
}

// GET /catalog/faculties/{id}/programs: the majors of one faculty.
export async function listPrograms(facultyId: number): Promise<Program[]> {
  return apiFetch<Program[]>(`/catalog/faculties/${facultyId}/programs`);
}

// GET /catalog/programs/{id}/courses: the courses of one curriculum version.
export async function listCourses(programId: number, version: string): Promise<Course[]> {
  const query = new URLSearchParams({ version });
  return apiFetch<Course[]>(`/catalog/programs/${programId}/courses?${query}`);
}
