import { apiFetch } from "@/lib/api";

// Types below match docs/openapi.json.

export type Profile = {
  email: string;
  name: string | null;
  student_no: string | null;
};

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
