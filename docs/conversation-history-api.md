# Conversation History API

**Owner:** Abdalla · **Reviewers:** Hassan (API contract, auth) and Omar (frontend)
**Status:** Complete - subtasks 1-10 of the Conversation History and API Client story.

## 1. Purpose and scope

A signed-in student can list their own past conversations and open one to read its messages and
source cards. This document fixes the routes, JSON shapes, source format and rules that the
frontend client and automatic contract checks build on.

The story covers **persisted conversation history**:

- list the student's conversations, newest first;
- open one conversation with its messages and sources;
- generate a title from the first question, rename and delete a conversation;
- generate the typed client from the OpenAPI contract (subtask 5);
- show history in the sidebar, reopen a conversation and start a new chat;
- show clear network/server errors with retry, plus history loading and empty states;
- keep the contract and client in sync with a drift test and a final login/chat/history check.

## 2. Authentication and ownership

- Every request sends `Authorization: Bearer <token>`.
- The student id always comes from the verified token, never from the query string or request body.
- A conversation belongs to exactly one student. Opening another student's conversation returns
  **404 Not Found**, not 403, so the API does not reveal that the conversation exists.
- Missing, invalid or expired tokens return **401 Unauthorized**.

> Current implementation note: history reads and writes go through `ConversationRepository` in
> PostgreSQL, and authentication uses the shared verified-JWT dependency. See section 9.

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
saved as a compact concept label in the question's language, not a copy of the question:

- greetings, filler and the question wording are reduced to a short topic of 2–6 words (at most
  48 characters, capped at 60);
- the main subject and intent are kept, and the title never answers or adds facts;
- a blank question becomes `New chat`;
- if the LLM cannot produce a usable title, the deterministic fallback collapses whitespace and
  cuts a long question at a word boundary, ending with `…`.

`generate_title` in `service.py` asks the LLM for the compact title and falls back to
`title_from_question` on failure or an empty reply. `POST /chat` uses it when it creates a
conversation for the first answered question. A manual rename replaces the generated title;
existing conversations keep their stored title until renamed.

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
7. **Title generation asks the LLM for a compact concept, with a deterministic fallback.** A raw
   question copied into the sidebar is often too long and not a useful label. The LLM produces a
   short topic in the student's language, and the fallback keeps saving reliable if the LLM is
   unavailable. A student can always rename the result.

## 8. Dependencies and integration

| Dependency | Owner | Needed for |
|---|---|---|
| `conversations` and `messages` tables, with `sources` JSON | Marwa | Done: history reads and writes through `ConversationRepository`. |
| `conversations.student_id` index and `ON DELETE CASCADE` on messages | Marwa | Correct ownership queries and clean deletes. |
| `get_current_student_id` from the verified JWT | Hassan | Done: history uses the real token dependency. |
| Source shape shared with `/chat` | Hassan | History reuses `app.assistant.chat.schemas.Source`. |
| Generated OpenAPI types | Abdalla | `frontend/src/lib/api-schema.ts`, checked by `npm run api:check`. |
| Sidebar and source-card components | Omar | Done: consume the routes in this document. |
| Contract drift test | Abdalla | Done: backend contract test and frontend `api:check` in CI. |
| Login, chat and history integration test | Abdalla | Done: `tests/conversations/test_integration_flow.py`. |

## 9. Current implementation status

History is stored in PostgreSQL, and follows staging's module contract:

- `backend/app/conversations/service.py` holds the history logic and reads and writes through
  `ConversationRepository` (`app/db/conversation_repository.py`). It is plain Python with no
  FastAPI imports, like `catalog/service.py` and `records/service.py`.
- `POST /chat` saves every answered question: the first one creates the conversation (titled with
  `generate_title`, which asks the LLM for a compact concept and falls back to
  `title_from_question`), and each question and answer is stored with the answer's sources. The
  response and the stream's `done` event return `conversation_id`; sending it back continues the
  conversation. Answer cards and suggestions are not stored, so a reopened chat shows the plain
  answer with its source cards.
- `router.py` uses the shared `app.auth.dependencies.get_current_student_id` dependency, which
  reads the verified JWT, and `get_db` for the database session.
- `schemas.py` reuses `Mode` and `Source` from `app.assistant.chat.schemas`, so a source card has the
  same shape in live chat and history.
- Tests cover ownership, ordering, pagination, mode filtering, empty history, messages, sources,
  title generation, rename validation and delete.
- Rename and delete are stored; deleting a conversation also deletes its messages.
- `docs/openapi.json` is regenerated, so the contract test includes all four history routes.
- `frontend/src/lib/api-schema.ts` is generated from `docs/openapi.json` with `npm run api:generate`.
- `frontend/src/lib/history.ts` is the typed history client: `listConversations`, `getConversation`,
  `renameConversation` and `deleteConversation`, reusing the shared API helpers for authentication
  and errors.
- `npm run api:check` regenerates the schema in memory and fails when the committed client drifts
  from the contract. CI runs it before lint and typecheck.
- `frontend/src/features/chat/HistoryList.tsx` renders the sidebar list from `listConversations`,
  with the mode label and loading, empty and error states. Rows are buttons; the open conversation
  is highlighted.
- `frontend/src/app/chat/page.tsx` loads the selected conversation with `getConversation`, maps its
  messages and source cards into the existing message list, and uses the conversation mode for the
  assistant label. **New chat** clears the screen. Sending a question while a saved conversation is
  open starts a new chat. Follow-ups in a live chat send its `conversation_id`, so they stay in the
  same conversation, and the sidebar reloads after each saved answer.
- Failed conversation opens and chat sends show a clear network or server message with a **Try
  again** action. Failed sends remove the optimistic user and assistant messages before retrying,
  so the retry does not duplicate a turn.
- `HistoryList` already shows loading, empty and error states with **Try again**; the integrated
  branch verifies those states together with the chat error retry flow.
- `backend/tests/conversations/test_integration_flow.py` exercises login, chat (JSON and streamed),
  follow-up continuation, history, rename and delete together. `tests/core/test_openapi.py` checks
  that the committed contract matches the API and includes the login, chat and history routes.

## 10. Acceptance criteria mapping

| Criterion | Where |
|---|---|
| List only the student's conversations, newest first, with mode | `GET /conversations`, ownership test |
| Open a conversation with messages and sources | `GET /conversations/{id}`, detail test |
| A student cannot open another student's conversation | 404 test with two tokens |
| Empty history returns an empty list | empty-student test |
| Missing/invalid token is rejected | 401 tests |
| Source cards carry title, page, version and excerpt | source fields + detail test |
| Title comes from the first question as a compact concept | `generate_title` + fallback + unit tests |
| A student can rename their own conversation | `PATCH`, detail/list assertions |
| A student can delete their own conversation | `DELETE` 204, 404 after delete |
| Rename/delete of another student's conversation is not found | ownership tests |
| Blank or over-long titles are rejected | 422 tests |
| Typed client matches the contract | generated `api-schema.ts` + `npm run api:check` |
| Sidebar lists conversations with a mode label | `frontend/src/features/chat/HistoryList.tsx` |
| Reopening a conversation shows its messages and source cards | `getConversation` + `frontend/src/app/chat/page.tsx` |
| A student can start a new chat | **New chat** button and `handleNewChat` |
| Selecting a sidebar row opens that conversation | `HistoryList` row buttons + active highlight |
| History loading, empty and error states | `HistoryList` + `test_empty_history_returns_empty_list` |
| Network and server errors show a clear message and retry | `frontend/src/app/chat/page.tsx` + `HistoryList.tsx` |
| Contract test fails when client and API drift apart | `tests/core/test_openapi.py`, `frontend/scripts/check-api.mjs`, CI |
| Final login, chat and history integration check | `tests/conversations/test_integration_flow.py`, section 11 |

## 11. Final integration check

Run the automated contract and integration checks first:

```bash
cd backend
python -m pytest tests/conversations/test_integration_flow.py tests/core/test_openapi.py -q

cd ../frontend
npm run api:check
```

`test_integration_flow.py` covers login, a first chat question, sidebar history, opening the
conversation with sources, a follow-up in the same conversation, rename and delete in both JSON and
streamed chat modes.

For the manual API check, sign in first and put the returned access token in `TOKEN`:

```bash
TOKEN="<access token from POST /auth/login>"

curl http://localhost:8000/conversations \
  -H "Authorization: Bearer $TOKEN"

curl http://localhost:8000/conversations/1 \
  -H "Authorization: Bearer $TOKEN"

curl -X PATCH http://localhost:8000/conversations/1 \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title": "Prerequisites for CSCI 305"}'

curl -i -X DELETE http://localhost:8000/conversations/1 \
  -H "Authorization: Bearer $TOKEN"
```

Use an id from the list: a new account has no conversations until it asks a question in the chat.

In the web app, after signing in:

1. Select a conversation under **Recent chats**. Its messages and source cards replace the chat,
   and the row is highlighted.
2. Select another conversation. The message list and assistant label follow the selected mode.
3. Choose **New chat** in the header. The conversation clears.
4. Ask a question and a follow-up. The chat appears under **Recent chats** after the first answer,
   and the follow-up is added to the same conversation.
5. With a saved conversation open, send a question. UniMind starts a new chat instead of appending
   to the saved one.
6. Fail a history, open or chat request (or disconnect the API) and check that a clear message and
   **Try again** appear; retry after restoring the API and verify the result appears once.

Check the generated client too:

```bash
cd frontend
npm run api:check
npm run typecheck
```
