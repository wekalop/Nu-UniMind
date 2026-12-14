import type { Source } from "@/lib/chat";

export type MessageRole = "user" | "assistant";

export type ChatMessage = {
  id: string;
  role: MessageRole;
  content: string;
  sources?: Source[];
};
