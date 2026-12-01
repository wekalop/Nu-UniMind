import { apiFetch } from "@/lib/api";

// Types below match docs/openapi.json.

export type ChatMode = "academic" | "docs";

export type ChatRequest = {
  mode: ChatMode;
  question: string;
};

export type Source = {
  title: string;
  page: number;
  version: string;
  excerpt?: string | null;
  document_id?: string | null;
};

export type ChatResponse = {
  answer: string;
  sources: Source[];
};

// POST /chat: send a question to the selected assistant.
export async function sendChat(
  mode: ChatMode,
  question: string,
): Promise<ChatResponse> {
  const body: ChatRequest = {
    mode,
    question,
  };

  return apiFetch<ChatResponse>("/chat", {
    method: "POST",
    body: JSON.stringify(body),
  });
}
