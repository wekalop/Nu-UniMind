import { apiFetch } from "@/lib/api";
import type { components } from "@/lib/api-schema";

// Types below are generated from docs/openapi.json. Do not edit them by hand.

export type StudentRecordIn = components["schemas"]["StudentRecordIn"];
export type StudentRecord = components["schemas"]["StudentRecord"];
export type RecordCourse = components["schemas"]["RecordCourse"];

// PUT /me/record: save the record from onboarding, replacing any earlier one.
export async function saveRecord(record: StudentRecordIn): Promise<StudentRecord> {
  return apiFetch<StudentRecord>("/me/record", {
    method: "PUT",
    body: JSON.stringify(record),
  });
}
