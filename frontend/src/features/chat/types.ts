import type { ChatResponse, Source } from "@/lib/chat";

export type MessageRole = "user" | "assistant";

export type StructuredAnswer = NonNullable<
  ChatResponse["structured"]
>;

export type Suggestion =
  ChatResponse["suggestions"][number];

export const SUPPORTED_ACTION_TARGETS = new Set(["/profile", "/onboarding", "/academics"]);

export type ChatMessage = {
  id: string;
  role: MessageRole;
  content: string;
  sources?: Source[];
  structured?: StructuredAnswer | null;
  suggestions?: Suggestion[];
};
