import { apiFetch, apiRequest } from "@/lib/api";
import type { components, operations } from "@/lib/api-schema";

// Types below are generated from docs/openapi.json. Do not edit them by hand.

export type ConversationMode = components["schemas"]["ConversationSummary"]["mode"];
export type ConversationSource = components["schemas"]["Source"];
export type ConversationMessage = components["schemas"]["Message"];
export type ConversationSummary = components["schemas"]["ConversationSummary"];
export type ConversationDetail = components["schemas"]["ConversationDetail"];
export type ConversationList = components["schemas"]["ConversationList"];
export type ConversationRename = components["schemas"]["ConversationRename"];

export type ConversationListQuery = NonNullable<
  operations["list_conversations_conversations_get"]["parameters"]["query"]
>;

// GET /conversations: the signed-in student's conversations, newest first.
export async function listConversations(
  query: ConversationListQuery = {},
  signal?: AbortSignal,
): Promise<ConversationList> {
  const params = new URLSearchParams();

  if (query.mode) params.set("mode", query.mode);
  if (query.limit !== undefined) params.set("limit", String(query.limit));
  if (query.offset !== undefined) params.set("offset", String(query.offset));

  const search = params.toString();
  return apiFetch<ConversationList>(`/conversations${search ? `?${search}` : ""}`, {
    signal,
  });
}

// GET /conversations/{conversation_id}: one conversation with its messages and sources.
export async function getConversation(
  conversationId: number,
  signal?: AbortSignal,
): Promise<ConversationDetail> {
  return apiFetch<ConversationDetail>(`/conversations/${conversationId}`, {
    signal,
  });
}

// PATCH /conversations/{conversation_id}: replace a conversation's title.
export async function renameConversation(
  conversationId: number,
  title: string,
  signal?: AbortSignal,
): Promise<ConversationSummary> {
  const body: ConversationRename = { title };

  return apiFetch<ConversationSummary>(`/conversations/${conversationId}`, {
    method: "PATCH",
    body: JSON.stringify(body),
    signal,
  });
}

// DELETE /conversations/{conversation_id}: delete the conversation and its messages.
export async function deleteConversation(
  conversationId: number,
  signal?: AbortSignal,
): Promise<void> {
  await apiRequest(`/conversations/${conversationId}`, {
    method: "DELETE",
    signal,
  });
}
