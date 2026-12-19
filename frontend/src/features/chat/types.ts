import type { ChatResponse, Source } from "@/lib/chat";

export type MessageRole = "user" | "assistant";

export type StructuredAnswer = NonNullable<
  ChatResponse["structured"]
>;

export type Suggestion =
  ChatResponse["suggestions"][number];

export type ChatMessage = {
  id: string;
  role: MessageRole;
  content: string;
  sources?: Source[];
  structured?: StructuredAnswer | null;
  suggestions?: Suggestion[];
};
