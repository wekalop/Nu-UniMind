
import type { ChatResponse, Source } from "@/lib/chat";

export type MessageRole = "user" | "assistant";

export type StructuredAnswer = NonNullable<
  ChatResponse["structured"]
>;

export type ChatMessage = {
  id: string;
  role: MessageRole;
  content: string;
  sources?: Source[];
  structured?: StructuredAnswer | null;
};
