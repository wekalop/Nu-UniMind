# Conversation History API

**Owner:** Abdalla · **Reviewers:** Hassan (API contract, auth) and Omar (frontend)
**Status:** Implemented - subtasks 1-10 of the Conversation History and API Client story.

## 1. Purpose and scope

A signed-in student can list their own past conversations and open one to read its messages and
source cards. This document fixes the routes, JSON shapes, source format and rules that the
frontend client builds on.

Phase 1 covers **read-only history**:

- list the student's conversations, newest first;
- open one conversation with its messages and sources.

Subtask 4 adds title generation, rename and delete. The typed client is subtask 5. This document is
the contract those subtasks build on.

## 2. Authentication and ownership

- Every request sends `Authorization: Bearer <token>`.
- The student id always comes from the verified token, never from the query string or request body.
- A conversation belongs to exactly one student. Opening another student's conversation returns
  **404 Not Found**, not 403, so the API does not reveal that the conversation exists.
- Missing, invalid or expired tokens return **401 Unauthorized**.
- History reads and writes use the `conversations` and `messages` tables through
  `ConversationRepository`; the token's student id scopes every query.

## 3. Routes

### `GET /conversations`

List the signed-in student's conversations, newest first.

| Query parameter | Type | Default | Rules |
|---|---|---|---|
| `mode` | `academic` or `docs` | none (all) | Optional filter. Invalid values return 422. |
| `limit` | integer | 50 | 1–100. |
| `offset` | integer | 0 | 0 or more. |

**200 response**

```json
{
  "conversations": [
    {
      "id": 101,
      "title": "Can I take Machine Learning next semester?",
      "mode": "academic",
      "created_at": "2026-11-06T09:15:00Z",
      "updated_at": "2026-11-06T09:15:30Z",
      "message_count": 2
    },
    {
      "id": 102,
      "title": "How do I request an official transcript?",
      "mode": "docs",
      "created_at": "2026-11-05T14:30:00Z",
      "updated_at": "2026-11-05T14:30:40Z",
      "message_count": 2
    }
  ],
  "total": 2
}
```

`total` is the number of matching conversations before `limit` and `offset` are applied.

### `GET /conversations/{conversation_id}`

Open one conversation that belongs to the signed-in student.

**200 response**

```json
{
  "id": 101,
  "title": "Can I take Machine Learning next semester?",
  "mode": "academic",
  "created_at": "2026-11-06T09:15:00Z",
  "updated_at": "2026-11-06T09:15:30Z",
  "messages": [
    {
      "id": 1001,
      "role": "user",
      "content": "Can I take Machine Learning next semester?",
      "sources": [],
      "created_at": "2026-11-06T09:15:00Z"
    },
    {
      "id": 1002,
      "role": "assistant",
      "content": "Yes, if you pass MATH 251 this term.",
      "sources": [
        {
          "title": "Academic Bylaws, Article 14: Prerequisites and credit load",
          "page": 12,
          "version": "2023",
          "excerpt": "A student may register for a course only if the published prerequisites are satisfied.",
          "document_id": "bylaws-2023-art14"
        }
      ],
      "created_at": "2026-11-06T09:15:30Z"
    }
  ]
}
```

Messages are ordered oldest first, like a chat.

### `PATCH /conversations/{conversation_id}`

Rename one conversation that belongs to the signed-in student.

**Request**

```json
{
  "title": "Prerequisites for CSCI 305"
}
```

`title` is trimmed, must contain at least one character, and is limited to 200 characters.

**200 response**

The same summary shape as a list row, so the sidebar can replace the row in place:

```json
{
  "id": 101,
  "title": "Prerequisites for CSCI 305",
  "mode": "academic",
  "created_at": "2026-11-06T09:15:00Z",
  "updated_at": "2026-11-06T09:15:30Z",
  "message_count": 2
}
```

Renaming does not change `updated_at`, so the list stays ordered by the last message.

### `DELETE /conversations/{conversation_id}`

Delete one conversation and its messages. **204 No Content** on success.

Deleting a conversation that does not exist, or belongs to another student, returns 404. `GET` and
`PATCH` use the same rule, so the API never reveals that an id is valid.

### Title generation

A conversation's title is generated from the student's first question when the conversation is
saved:

- whitespace is collapsed;
- a question of up to 60 characters is kept as-is;
- a longer question is cut at a word boundary and ends with `…`;
- a blank question becomes `New chat`.

`title_from_question` in `service.py` owns this rule. `POST /chat` calls it when it saves the first
question. A manual rename replaces the generated title.

### Saving chats from `POST /chat`

`POST /chat` saves the question and the completed answer to the signed-in student's history:

- omit `conversation_id` to start a new conversation. Its title comes from the first question;
- send `conversation_id` to append a follow-up to a saved conversation;
- a conversation owned by another student returns 404;
- sending the other assistant's mode for an existing conversation returns 409;
- only a successfully completed answer is saved; a search or LLM failure saves nothing.

**Request**

```json
{
  "mode": "academic",
  "question": "Can I take Machine Learning next semester?",
  "stream": true,
  "conversation_id": 101
}
```

`conversation_id` is optional. The same field is accepted for streamed and non-streamed requests.

**Response**

The JSON response and the streamed `done` event both include the saved conversation:

```json
{
  "answer": "Yes, if you pass MATH 251 this term.",
  "sources": [],
  "conversation_id": 101,
  "conversation_title": "Can I take Machine Learning next semester?"
}
```

The frontend keeps that id, appends later questions to the same conversation, refreshes the history
sidebar after a successful send, and shows the saved conversation title in the chat header.

## 4. Source format

Every assistant message carries the sources it used. The source card needs enough information for
the UI to show a numbered card and, later, open the document.

| Field | Type | Required | Meaning |
|---|---|---|---|
| `title` | string | yes | Document or section title. |
| `page` | integer | yes | Page number in the source document (1 or more). |
| `version` | string | yes | Version or effective date, e.g. `2023` or `Sept 2026`. |
| `excerpt` | string or null | no | The passage the answer used. The UI shows it under the title. |
| `document_id` | string or null | no | Stable id used to open the document in a later subtask. |

History reuses the `Source` model from `app.assistant.chat.schemas`, so live chat and history
cannot drift: `title`, `page` and `version` are required, and `excerpt` and `document_id` are
optional.

## 5. Ordering

Conversations are sorted by `updated_at` descending, then `id` descending as a tie-breaker.
`updated_at` is the time of the most recent message. This means a reopened or continued chat moves
to the top of the sidebar, and it does not require a new database column: it can be calculated from
`MAX(messages.created_at)`.

## 6. Errors

All failures use the project error format:

```json
{
  "error": {
    "code": "not_found",
    "message": "Conversation not found",
    "request_id": "..."
  }
}
```

| Status | When |
|---|---|
| 401 | Missing, invalid or expired token. |
| 404 | Conversation does not exist, or belongs to another student. |
| 409 | `POST /chat` continues a conversation with the other assistant's mode. |
| 422 | Invalid `mode`, `limit`, `offset`, `conversation_id` or `title`. |
| 500 | Unexpected server error. |

## 7. Decisions for review

1. **Show all conversations with a mode label, not one list per assistant.** The sidebar can
   optionally filter with `?mode=academic` or `?mode=docs`. The final user story says “list their
   own conversations, newest first, with the mode of each”; the frontend design also shows mixed
   recent chats.
2. **404 for another student's conversation.** A 403 would confirm that the id exists.
3. **Optional `excerpt` and `document_id` on sources.** The source card needs an excerpt; dropping
   it would force the frontend to fetch the document just to render a card.
4. **`updated_at` is computed from the last message.** It gives useful “recent chats” ordering
   without adding a column to Marwa's schema.
5. **Pagination defaults to 50, maximum 100.** Phase 1 lists are small, but the shape is ready.
6. **`PATCH` returns the list row shape; `DELETE` returns 204.** The sidebar can replace or remove
   a row without a second request, and a successful delete has no body.
7. **Title generation is deterministic, not an LLM call.** It is free, predictable and fast, and a
   student can always rename the result.

## 8. Dependencies and integration

| Dependency | Owner | Needed for |
|---|---|---|
| `conversations` and `messages` tables, with `sources` JSON | Marwa | Done: `ConversationRepository` reads and writes them. |
| `conversations.student_id` index and `ON DELETE CASCADE` on messages | Marwa | Done: ownership queries and clean deletes. |
| `get_current_student_id` from the verified JWT | Hassan | Done: every history and chat request uses it. |
| Source shape shared with `/chat` | Hassan | Done: history reuses `app.assistant.chat.schemas.Source`. |
| Chat persistence | Abdalla | Done: `POST /chat` saves both messages and returns the conversation id. |
| Generated OpenAPI types | Abdalla | Done: `frontend/src/lib/api-schema.ts`, checked by `npm run api:check`. |
| Sidebar and source-card components | Omar | Done: they consume the routes in this document. |

## 9. Current implementation status

All subtasks are implemented and connected end to end:

- `backend/app/conversations/service.py` is plain Python with no FastAPI imports. It converts
  repository data into the response schemas and owns `title_from_question`.
- `backend/app/db/conversation_repository.py` has create, add-message, list, get, rename and delete
  functions. Every query is scoped by the token's student id; a missing or foreign conversation is
  reported as 404.
- `backend/app/conversations/router.py` injects the verified student id and `get_db`, so history is
  persisted in PostgreSQL rather than held in a process-local mock.
- `backend/app/assistant/chat/service.py` saves the user question and completed assistant answer
  together. It creates a conversation with the generated title or appends to the optional
  `conversation_id`, and the response carries `conversation_id` and `conversation_title`.
- `schemas.py` reuses `Mode` and `Source` from `app.assistant.chat.schemas`, so live chat and history
  cannot drift.
- Backend tests use the PostgreSQL `db` fixture and cover create, list, open, ordering, pagination,
  mode filtering, empty history, ownership, sources, title generation, rename, delete, chat saving,
  streaming persistence, continuation, mode mismatch and unauthorized access.
- `docs/openapi.json` is regenerated and includes the four history routes plus the chat request and
  response fields. The contract test fails when the generated client drifts.
- `frontend/src/lib/history.ts` and `frontend/src/lib/chat.ts` are the typed clients. The chat client
  sends `conversation_id` when continuing a saved conversation.
- `frontend/src/features/chat/HistoryList.tsx` renders loading, empty and error states with retry.
  It refetches after a successful send so a new or continued conversation updates in the sidebar.
- `frontend/src/app/chat/page.tsx` loads a saved conversation, appends follow-up questions to it,
  keeps the saved title, maps source cards into the message list, and offers a retry when opening a
  conversation fails. **New chat** clears the screen.

## 10. Acceptance criteria mapping

| Criterion | Where |
|---|---|
| List only the student's conversations, newest first, with mode | `GET /conversations`, ownership test |
| Open a conversation with messages and sources | `GET /conversations/{id}`, detail test |
| A student cannot open or continue another student's conversation | 404 tests with two tokens |
| Empty history returns an empty list | empty-student test |
| Missing/invalid token is rejected | 401 tests |
| Source cards carry title, page, version and excerpt | source fields + detail test |
| Title comes from the first question | `title_from_question` + chat persistence test |
| A student can rename their own conversation | `PATCH`, detail/list assertions |
| A student can delete their own conversation and its messages | `DELETE` 204, 404 after delete, cascade test |
| Rename/delete of another student's conversation is not found | ownership tests |
| Blank or over-long titles are rejected | 422 tests |
| Chat saves the question and answer | `POST /chat` integration test |
| Chat continues an existing conversation | optional `conversation_id` + continuation test |
| Typed client matches the contract | generated `api-schema.ts` + `npm run api:check` |
| Sidebar lists conversations with a mode label and refreshes | `HistoryList` + `refreshKey` |
| Reopening a conversation shows its messages and source cards | `getConversation` + `chat/page.tsx` |
| A student can start a new chat | **New chat** button and `handleNewChat` |
| Selecting a sidebar row opens that conversation | `HistoryList` row buttons + active highlight |
| Open failures show a clear message and retry | `openRetryId` + **Try again** button |

## 11. Manual check

Sign in first and put the returned access token in `TOKEN`. The first chat creates a real history
row; copy its `conversation_id` from the response into `CONVERSATION_ID`:

```bash
TOKEN="<access token from POST /auth/login>"

curl -X POST http://localhost:8000/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"mode": "docs", "question": "How do I request an official transcript?"}'

CONVERSATION_ID=<conversation_id from the response>

curl http://localhost:8000/conversations \
  -H "Authorization: Bearer $TOKEN"

curl http://localhost:8000/conversations/$CONVERSATION_ID \
  -H "Authorization: Bearer $TOKEN"

curl -X PATCH http://localhost:8000/conversations/$CONVERSATION_ID \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title": "Transcript request steps"}'

curl -X POST http://localhost:8000/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"mode\": \"docs\", \"question\": \"What does it cost?\", \"conversation_id\": $CONVERSATION_ID}"

curl -i -X DELETE http://localhost:8000/conversations/$CONVERSATION_ID \
  -H "Authorization: Bearer $TOKEN"
```

In the web app, after signing in:

1. Ask a question. The new conversation appears under **Recent chats** with a generated title.
2. Select another conversation. Its messages and source cards load, and the row is highlighted.
3. Send a follow-up while a saved conversation is open. The answer is appended and saved, and the
   conversation moves to the top of the sidebar.
4. Choose **New chat** in the header. The conversation clears.
5. Stop the API or go offline and select a saved row. A clear error appears with **Try again**.

Check the generated client too:

```bash
cd frontend
npm run api:check
npm run typecheck
```
