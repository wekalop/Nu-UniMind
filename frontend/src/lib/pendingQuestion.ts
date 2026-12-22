import type { ChatMode } from "@/lib/chat";

const KEY = "unimind_pending_question";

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
