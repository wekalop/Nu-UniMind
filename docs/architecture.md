# Architecture

## Overview

```mermaid
flowchart LR
    S[Student browser] -->|HTTPS + JWT| W[frontend: Next.js]
    W -->|"POST /chat { mode, question }"| C[chat]
    C --> AU[auth: verify token]
    C --> R[rag: RAG pipeline]
    R -->|academic mode only| DB[(PostgreSQL)]
    R --> VS[vector: VectorStore]
    VS --> V[(Vector DB)]
    R -->|answer from given context only| L[LLM API]
    C -->|save message| DB
```

One FastAPI app, split into modules by folder. No microservices, no queues.

| Module | Responsibility |
|---|---|
| `auth/` | `POST /auth/login`, JWT issue and verification, own-record rule |
| `chat/` | `POST /chat`, streaming, saving messages, conversation history |
| `rag/` | `RagPipeline.answer(question, mode, student_id)` with the Academic and Docs branches |
| `db/` | PostgreSQL models, session, migrations, `StudentRepository` |
| `vector/` | `VectorStore.search(kind, query, filters)` and `ingest(file, metadata)` over the Vector DB |

PostgreSQL holds users, student records and conversations. The Vector DB holds bylaw and procedure
chunks. Code only reaches the Vector DB through `VectorStore`, and never names a specific product.

## Backend module contract

Every module under `backend/app/` uses the same files. `rag` and `vector` have no HTTP endpoints,
so they have no `router.py`:

| File | Contains | Must not contain |
|---|---|---|
| `router.py` | FastAPI endpoints, dependency wiring, HTTP status codes | business logic, SQL |
| `schemas.py` | Pydantic request and response models | DB models |
| `service.py` | Plain Python logic, callable from tests and other modules | FastAPI imports |

Modules call each other through `service.py`, never through HTTP.

Cross-cutting code lives in `app/core/`:

| File | Purpose |
|---|---|
| `config.py` | The only place settings are read from the environment |
| `logging.py` | Log format (text locally, JSON on staging and production), request id in every line |
| `middleware.py` | Request id (`X-Request-ID`), request timing log, generic 500 for unhandled errors |
| `errors.py` | `AppError` and the uniform error body `{"error": {code, message, request_id}}` |
| `health.py` | `GET /health` (liveness) and `GET /health/ready` (database check) |

## Request flow (`POST /chat`)

1. The student logs in with `POST /auth/login` and gets a JWT.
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

[openapi.json](openapi.json) is the contract for `POST /auth/login` and `POST /chat`. Generate the
typed client from it, or call the running API, which returns the same mock responses for now:

- `POST /auth/login` returns `mock-STU-001` for any email and password, except the password
  `wrong-password`, which returns 401 `invalid_credentials`.
- Protected routes take `Authorization: Bearer mock-<student_id>` and read the student id with
  `get_current_student_id` from `app/auth/dependencies.py`. The real JWT check replaces it later.
- `POST /chat` returns a fixed answer with sources per mode.

After changing an endpoint, run `python scripts/export_openapi.py` from `backend/`. A test fails if
the file and the API drift apart.

## Environments

| Environment | Branch | Compose command |
|---|---|---|
| Development | any work branch | `docker compose up` (base + override, hot reload) |
| Staging | `staging` | `docker compose -f docker-compose.yml --env-file .env.staging up -d --build` |
| Production | `main` | `docker compose -f docker-compose.yml --env-file .env.production up -d --build` |

The API refuses to start on staging or production with the default JWT secret.
