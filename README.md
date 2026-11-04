# UniMind

An AI university companion for students. A student logs in, picks an assistant, asks a question
and gets a clear answer with its sources.

- **Academic Assistant**: answers questions about the student's own studies from their record and
  the bylaws that apply to them.
- **Docs Assistant**: answers questions about university procedures and document requests.

The student switches between the two with a button. Both use the same `POST /chat` endpoint and
RAG pipeline; only the `mode` differs.

> Phase 1 scope: BSc Computer Science (2023 curriculum), synthetic student records.

---

## Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js + React + TypeScript (`frontend/`) |
| Backend | FastAPI, one app with modules by folder (`backend/`) |
| Database | PostgreSQL 16 (users, student records, conversations) |
| Vector DB | Bylaw and procedure chunks, behind the `VectorStore` interface |
| Migrations | Alembic (`backend/app/db/migrations/`) |
| AI | RAG over bylaws and procedures + an LLM API |
| Runtime | Docker Compose |

## Repository layout

```
.
├─ backend/                     FastAPI backend
│  ├─ app/
│  │  ├─ main.py                app factory, router wiring
│  │  ├─ core/                  config, logging, errors, middleware, health
│  │  ├─ auth/                  POST /auth/login, JWT, own-record rule  (Marwa)
│  │  ├─ chat/                  POST /chat, conversation history        (Hassan, Abdalla)
│  │  ├─ rag/                   RAG pipeline: academic and docs modes   (Hassan)
│  │  ├─ db/                    models, session, Alembic migrations     (Marwa)
│  │  └─ vector/                VectorStore: ingest and search          (Farha)
│  ├─ scripts/                  one-off scripts (ingestion, seeding)
│  └─ tests/                    mirrors app/ - each owner tests their folder
├─ frontend/                    Next.js frontend                        (Omar, Abdalla)
│  └─ src/
│     ├─ app/                   routes (App Router)
│     ├─ components/            shared UI
│     ├─ features/              chat, academics, procedures
│     ├─ lib/                   API client, env, helpers
│     └─ styles/                design tokens
├─ data/                        sources, synthetic students, reviewed examples
├─ docs/                        architecture, diagrams, user stories
├─ infra/postgres/              database init scripts
├─ .github/                     CI, PR and issue templates
├─ docker-compose.yml           base stack (all environments)
└─ docker-compose.override.yml  local dev overrides (hot reload)
```

## Getting started

### Prerequisites

- Docker Desktop
- Python 3.12+ and Node.js 20+ (only if you run services outside Docker)

### Run everything with Docker

```bash
cp .env.example .env
docker compose up --build
```

| Service | URL |
|---|---|
| Web | http://localhost:3000 |
| API | http://localhost:8000 |
| API docs (Swagger) | http://localhost:8000/docs |
| Health (liveness) | http://localhost:8000/health |
| Health (DB ready) | http://localhost:8000/health/ready |

### Run the backend without Docker

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env
docker compose up -d db            # from the repo root, only the database
alembic upgrade head
uvicorn app.main:app --reload
```

### Run the frontend without Docker

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

## Environments and branches

| Branch | Environment | Env file | Purpose |
|---|---|---|---|
| `main` | Production (live) | `.env.production` | What students use. Only receives tested releases from `staging`. |
| `staging` | Staging (testing) | `.env.staging` | Integration branch. Every feature lands here first and is tested. |
| `feat/*`, `fix/*`, ... | Local | `.env` | Day-to-day work, branched from `staging`. |

```
feat/academics-eligibility ─┐
fix/auth-token-expiry  ─────┼─► staging ──(release PR)──► main
docs/rag-readme  ───────────┘
```

Deploying a given environment:

```bash
docker compose -f docker-compose.yml --env-file .env.staging up -d --build
```

Full workflow, naming rules and review rotation: [CONTRIBUTING.md](CONTRIBUTING.md).

## Quality checks

```bash
# Backend
cd backend && ruff check . && ruff format --check . && pytest

# Frontend
cd frontend && npm run lint && npm run typecheck && npm run build
```

The same checks run in CI on every pull request to `staging` and `main`.

## Debugging tips

- Every response carries an `X-Request-ID` header. The same id appears in every API log line
  for that request, so you can grep the logs for it.
- Errors always come back as `{"error": {"code", "message", "request_id"}}`.
- `GET /health/ready` tells you immediately whether the API can reach the database.
- Set `LOG_LEVEL=DEBUG` in `.env` to see SQL-level and request timing logs.
- `docker compose logs -f backend` follows API logs; `docker compose exec db psql -U unimind` opens
  a database shell.

## Team

| Person | Area |
|---|---|
| Hassan | Chat API and RAG pipeline, repo setup |
| Farha | Vector DB ingestion and retrieval |
| Omar | Login and two-button chat UI |
| Abdalla | Chat history and source cards |
| Marwa | PostgreSQL schema, student records, JWT auth |

## License

[MIT](LICENSE)
