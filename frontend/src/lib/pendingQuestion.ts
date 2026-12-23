import type { ChatMode } from "@/lib/chat";

const KEY = "unimind_pending_question";
const CONVERSATION_KEY = "unimind_pending_conversation";

export type PendingQuestion = { mode: ChatMode; question: string };

// Keep a question asked on another page for the chat page to send. It stays out of the URL.
export function savePendingQuestion(pending: PendingQuestion): void {
  sessionStorage.setItem(KEY, JSON.stringify(pending));
}

// Take the waiting question, if any. It is removed, so a page refresh does not send it again.
export function takePendingQuestion(): PendingQuestion | null {
  const saved = sessionStorage.getItem(KEY);
  sessionStorage.removeItem(KEY);
  return saved ? (JSON.parse(saved) as PendingQuestion) : null;
}

// Keep a saved conversation picked on another page for the chat page to open.
export function savePendingConversation(conversationId: number): void {
  sessionStorage.setItem(CONVERSATION_KEY, String(conversationId));
}

// Take the waiting conversation, if any.
export function takePendingConversation(): number | null {
  const saved = sessionStorage.getItem(CONVERSATION_KEY);
  sessionStorage.removeItem(CONVERSATION_KEY);
  return saved ? Number(saved) : null;
}
