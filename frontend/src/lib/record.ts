import { apiFetch } from "@/lib/api";
import type { components } from "@/lib/api-schema";

// Types below are generated from docs/openapi.json. Do not edit them by hand.

export type StudentRecordIn = components["schemas"]["StudentRecordIn"];
export type StudentRecord = components["schemas"]["StudentRecord"];
export type RecordCourse = components["schemas"]["RecordCourse"];
export type Transcript = components["schemas"]["Transcript"];
export type TranscriptPreview = components["schemas"]["TranscriptPreview"];

export function previewTranscript(file: File, programId: number, version: string) {
  const query = new URLSearchParams({ program_id: String(programId), version });
  return apiFetch<TranscriptPreview>(`/me/transcripts/preview?${query}`, {
    method: "POST",
    headers: { "Content-Type": "application/pdf" },
    body: file,
  });
}

export function confirmTranscript(report: Transcript, curriculumId: number) {
  return apiFetch<Transcript>(`/me/transcripts?curriculum_id=${curriculumId}`, {
    method: "PUT",
    body: JSON.stringify(report),
  });
}

// PUT /me/record: save the record from onboarding, replacing any earlier one.
export async function saveRecord(record: StudentRecordIn): Promise<StudentRecord> {
  return apiFetch<StudentRecord>("/me/record", {
    method: "PUT",
    body: JSON.stringify(record),
  });
}
