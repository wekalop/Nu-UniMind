# Architecture

## Overview

```mermaid
flowchart LR
    S[Student browser] -->|HTTPS + JWT| W[web: Next.js]
    W -->|REST / streaming| A[api: FastAPI]
    A --> AG[assistant]
    AG --> AC[academics]
    AG --> K[knowledge]
    AC --> DB[(PostgreSQL + pgvector)]
    K --> DB
    AG -->|explain tool results only| L[LLM API]
    K -->|embeddings| L
```

One FastAPI app, split into modules by folder. No microservices, no queues, no separate vector
database: records and embeddings share one PostgreSQL instance.

## Backend module contract

Every module under `backend/app/` has the same three files:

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
| `middleware.py` | Request id (`X-Request-ID`) and request timing log |
| `errors.py` | `AppError` and the uniform error body `{"error": {code, message, request_id}}` |
| `health.py` | `GET /health` (liveness) and `GET /health/ready` (database check) |

## Request flow (`POST /chat`)

1. The web app sends `POST /chat` with a JWT.
2. `auth` verifies the student and resolves their own record id.
3. `assistant` finds the intent (academic, procedure, or both) and loads context.
4. It calls tools: `search_bylaws`, `search_procedures`, `check_eligibility`, `suggest_courses`,
   `run_audit`, `simulate`.
5. The LLM writes the answer from tool results only.
6. The answer streams back with source cards and, when useful, a checklist or plan card.

See [diagrams.md](diagrams.md) for the sequence and class diagrams.

## Environments

| Environment | Branch | Compose command |
|---|---|---|
| Development | any work branch | `docker compose up` (base + override, hot reload) |
| Staging | `staging` | `docker compose -f docker-compose.yml --env-file .env.staging up -d --build` |
| Production | `main` | `docker compose -f docker-compose.yml --env-file .env.production up -d --build` |

The API refuses to start on staging or production with the default JWT secret.
