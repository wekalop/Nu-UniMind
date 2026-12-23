# Architecture

## Overview

```mermaid
flowchart LR
    S[Student browser] -->|HTTPS + JWT| W[frontend: Next.js]
    W -->|"POST /chat { mode, question }"| C[chat]
    C --> AU[auth: verify token]
    C -->|academic mode only| AP[audit and planner: GPA, requirements, plan]
    AP --> DB[(PostgreSQL)]
    C --> R[rag: RAG pipeline]
    R --> VS[vector: VectorStore]
    VS --> V[(Vector DB)]
    R -->|answer from given context only| L[LLM API]
    C -->|read the record, save messages| DB
```

One FastAPI app, split into modules by folder. No microservices, no queues. The other diagrams are in
[diagrams.md](diagrams.md).

| Module | Responsibility |
|---|---|
| `auth/` | Registration with emailed codes, `POST /auth/login`, JWT issue and verification, own-record rule |
| `assistant/chat/` | `POST /chat`, streaming and saving messages |
| `conversations/` | `GET /conversations` and `GET /conversations/{id}`, plus `PATCH` (rename) and `DELETE`: the student's own chats with messages and sources; compact titles are generated from the first question |
| `catalog/` | Faculties, majors and courses for onboarding |
| `records/` | The student's self-entered record |
| `audit/` | The graduation audit: GPA, credits and requirement groups |
| `planner/` | The estimated study plan, built from the audit |
| `procedures/` | The University Procedures list and guides |
| `admin/` | Administrator sign-in and student accounts |
| `assistant/rag/` | `answer(question, mode, student, history)` with the Academic and Docs branches |
| `db/` | PostgreSQL models, session, migrations, `StudentRepository` |
| `assistant/vector/` | `VectorStore.search(kind, query, filters)` and `ingest(file, metadata)` over the Vector DB |

PostgreSQL holds accounts, verification codes, the faculty and course catalog, student records and conversations. The Vector DB holds bylaw and procedure
chunks. Code only reaches the Vector DB through `VectorStore`, and never names a specific product.

## Backend module contract

Every module under `backend/app/` uses the same files. `rag` and `vector` have no HTTP endpoints,
so they have no `router.py`:

| File | Contains | Must not contain |
|---|---|---|
| `router.py` | FastAPI endpoints, dependency wiring, HTTP status codes | business logic, SQL |
| `schemas.py` | Pydantic request and response models | DB models |
| `service.py` | Plain Python logic, callable from tests and other modules | FastAPI imports |

Modules call each other through Python functions, never through HTTP. The RAG workflow lives in `assistant/rag/pipeline.py`. The `app/conversations/` module exposes the history endpoints and follows the same contract.

Cross-cutting code lives in `app/core/`:

| File | Purpose |
|---|---|
| `config.py` | The only place settings are read from the environment |
| `logging.py` | Log format (text locally, JSON on staging and production), request id in every line |
| `middleware.py` | Request id (`X-Request-ID`), request timing log, generic 500 for unhandled errors |
| `errors.py` | `AppError` and the uniform error body `{"error": {code, message, request_id}}` |
| `health.py` | `GET /health` (liveness) and `GET /health/ready` (database check) |
| `email.py` | `get_email_sender()`: SMTP when `SMTP_HOST` is set, otherwise emails go to the log |

## Request flow (`POST /chat`)

1. The student registers (request code, verify, set password) or logs in with `POST /auth/login`,
   and gets a JWT. New students build their record with the catalog and record endpoints.
2. The student picks **Academic Assistant** or **Docs Assistant** with a button in the UI.
3. The web app sends `POST /chat` with the token and `{ mode, question }`.
4. `auth` verifies the token and returns the `student_id`.
5. `rag` runs the pipeline for that mode:
   - **Docs:** search the Vector DB for procedure documents, send the chunks to the LLM.
   - **Academic:** read the student's data from PostgreSQL, use it to search the Vector DB for the
     bylaws that apply to this student, send the question, student data and bylaw chunks to the LLM.
6. `chat` saves the message and streams the answer, and the web app shows source cards.

There is no intent detection: the button decides the mode. See [diagrams.md](diagrams.md) for the
use case, sequence and class diagrams.

## API contract

[openapi.json](openapi.json) is the contract for registration, login, the catalog, the record and
`POST /chat`. Generate the typed client from it, or call the running API:

- Registration is real (KAN-46): the code is emailed (or written to the log without SMTP), and
  setting the password creates the student and returns a login token.
- Password reset is real (KAN-54): `/auth/password-reset/request-code`, `/verify` and
  `/password` reuse the same codes for an email that already has an account.
- `POST /auth/login` is real (KAN-15): it checks the email and the bcrypt password hash and
  returns a JWT that holds the student id and expires after `JWT_EXPIRE_MINUTES`.
- Protected routes take `Authorization: Bearer <token>` and read the student id with
  `get_current_student_id` from `app/auth/dependencies.py` (KAN-16). Missing, forged and expired
  tokens get 401.
- `POST /chat` calls the RAG pipeline and returns an answer with sources per mode.
  Add `"stream": true` to the request body for Phase 1 backend streaming.
- The catalog has one faculty, one major and a few courses. Saving a record echoes it back.

After changing an endpoint, run `python scripts/export_openapi.py` from `backend/`. A test fails if
the file and the API drift apart.

### Phase 1 streaming

Send an authenticated `POST /chat` with
`{"mode":"academic","question":"Machine Learning prerequisites","stream":true}`.
The response is Server-Sent Events (`text/event-stream`):

- `delta`: JSON `{"text":"..."}` containing each text chunk as Gemini produces it.
- `done`: JSON containing the complete `answer` and `sources` in the existing response shape.
  Replace the accumulated draft with this answer: the pipeline finalizes citation numbers here.
- `error`: JSON containing `error.code`, `error.message`, and `error.request_id`.
  Stop reading and show the failure; the partial draft is incomplete. There is no `done` event.

Flow: verify token → retrieve passages → stream Gemini text → finalize citations → send `done`.
With no passages, only `done` is sent with the existing not-found answer. Once streaming starts,
HTTP status is 200, so failures use the `error` event. Authentication and validation still use
normal HTTP errors. The frontend must read the POST response using `fetch`; `EventSource`
does not send this JSON body or bearer header. The chat UI reads these events and updates one
assistant message as text arrives, then replaces it with the final answer and source cards.
Failed or interrupted streams discard the incomplete draft. Leaving chat or signing out aborts
the active request; Send stays disabled until the request finishes.
The history sidebar loads `GET /conversations`, and selecting a row opens
`GET /conversations/{id}` into the same message list with its source cards. A live chat saves each
answered question in PostgreSQL and sends its `conversation_id` with follow-ups so they stay in the
same conversation. A reopened saved conversation remains read-only in the chat screen, so sending
a question from it starts a new chat. Failed history, open and chat requests show a clear message
with a user-triggered retry; there are no background timers or queues.

## Environments

| Environment | Branch | Compose command |
|---|---|---|
| Development | any work branch | `docker compose up` (base + override, hot reload) |
| Staging | `staging` | `docker compose -f docker-compose.yml --env-file .env.staging up -d --build` |
| Production | `main` | `docker compose -f docker-compose.yml -f docker-compose.prod.yml --env-file .env.production up -d --build`, see [deployment.md](deployment.md) |

The API refuses to start on staging or production with the default JWT secret.
