import { apiFetch } from "@/lib/api";
import type { components } from "@/lib/api-schema";

// Types below are generated from docs/openapi.json. Do not edit them by hand.

export type Profile = components["schemas"]["Profile"];

// GET /me: the signed-in student's profile.
export async function getProfile(): Promise<Profile> {
  return apiFetch<Profile>("/me");
}

// PUT /me/profile: save the student's name and university ID.
export async function saveProfile(name: string, studentNo: string): Promise<Profile> {
  return apiFetch<Profile>("/me/profile", {
    method: "PUT",
    body: JSON.stringify({ name, student_no: studentNo }),
  });
}
