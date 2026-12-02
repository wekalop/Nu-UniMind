import { ApiError, apiFetch, apiRequest } from "@/lib/api";

// Types below match docs/openapi.json.

export type ChatMode = "academic" | "docs";

export type ChatRequest = {
  mode: ChatMode;
  question: string;
  stream?: boolean;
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

export async function streamChat(
  mode: ChatMode,
  question: string,
  onDelta: (text: string) => void,
  signal?: AbortSignal,
): Promise<ChatResponse> {
  const response = await apiRequest("/chat", {
    method: "POST",
    body: JSON.stringify({ mode, question, stream: true } satisfies ChatRequest),
    signal,
  });
  if (
    !response.body ||
    !response.headers.get("Content-Type")?.includes("text/event-stream")
  ) {
    throw new Error("Expected a streaming response");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    while (true) {
      const { value, done } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      let separator;
      while ((separator = /\r?\n\r?\n/.exec(buffer))) {
        const lines = buffer.slice(0, separator.index).split(/\r?\n/);
        buffer = buffer.slice(separator.index + separator[0].length);
        const event = lines
          .find((line) => line.startsWith("event:"))?.slice(6).trim();
        const data = lines
          .filter((line) => line.startsWith("data:"))
          .map((line) => line.slice(5).trimStart()).join("\n");
        if (!data) continue;
        const payload = JSON.parse(data);
        if (event === "delta") onDelta(payload.text);
        if (event === "done") return payload as ChatResponse;
        if (event === "error") {
          throw new ApiError(
            503, payload.error.code, payload.error.message, payload.error.request_id,
          );
        }
      }
      if (done) throw new Error("The answer stream ended before completion");
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}
