import { apiFetch } from "@/lib/api";
import type { components } from "@/lib/api-schema";

// Types below are generated from docs/openapi.json. Do not edit them by hand.

export type Procedure = components["schemas"]["Procedure"];
export type ProcedureDetail = components["schemas"]["ProcedureDetail"];

// GET /procedures: the services catalog.
export async function getProcedures(): Promise<Procedure[]> {
  return apiFetch<Procedure[]>("/procedures");
}

// GET /procedures/{slug}: one service with its guide.
export async function getProcedure(slug: string): Promise<ProcedureDetail> {
  return apiFetch<ProcedureDetail>(`/procedures/${encodeURIComponent(slug)}`);
}
