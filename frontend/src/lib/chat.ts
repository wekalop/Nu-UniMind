import { ApiError, apiFetch, apiRequest } from "@/lib/api";
import type { components } from "@/lib/api-schema";

// Types below are generated from docs/openapi.json. Do not edit them by hand.

export type ChatMode = components["schemas"]["ChatRequest"]["mode"];
export type ChatRequest = components["schemas"]["ChatRequest"];
export type Source = components["schemas"]["Source"];
export type ChatResponse = components["schemas"]["ChatResponse"];

// POST /chat: send a question to the selected assistant.
export async function sendChat(
  mode: ChatMode,
  question: string,
): Promise<ChatResponse> {
  const body: ChatRequest = {
    mode,
    question,
    stream: false,
  };

  return apiFetch<ChatResponse>("/chat", {
    method: "POST",
    body: JSON.stringify(body),
  });
}

// POST /chat with streaming: `onDelta` gets the text as it arrives, the promise the final
// answer. Pass `conversationId` to continue a conversation; leave it out to start one.
export async function streamChat(
  mode: ChatMode,
  question: string,
  onDelta: (text: string) => void,
  signal?: AbortSignal,
  conversationId?: number | null,
): Promise<ChatResponse> {
  const body: ChatRequest = { mode, question, stream: true };
  if (conversationId != null) body.conversation_id = conversationId;
  const response = await apiRequest("/chat", {
    method: "POST",
    body: JSON.stringify(body),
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
