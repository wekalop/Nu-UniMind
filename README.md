# UniMind

An AI university companion for students. A student logs in, picks an assistant, asks a question
and gets a clear answer with its sources.

**Live site:** <https://unimind-nu.spaincentral.cloudapp.azure.com>

- **Academic Assistant**: answers questions about the student's own studies from their record and
  the bylaws that apply to them.
- **Docs Assistant**: answers questions about university procedures and document requests.

The student switches between the two with a button. Both use the same `POST /chat` endpoint and
RAG pipeline; only the `mode` differs.

> Data starts with BSc Computer Science (2023 curriculum). Students enter their own record or use a sample record.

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
│  │  ├─ auth/                  registration, login, JWT, own-record    (Hassan)
│  │  ├─ catalog/               faculties, majors, courses              (Hassan)
│  │  ├─ records/               the student's self-entered record       (Hassan)
│  │  ├─ assistant/chat/        POST /chat, conversation history        (Hassan, Abdalla)
│  │  ├─ assistant/rag/         RAG pipeline: academic and docs modes   (Hassan)
│  │  ├─ db/                    models, session, Alembic migrations     (Marwa)
│  │  └─ assistant/vector/      VectorStore: ingest and search          (Farha)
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
| Vector DB dashboard | http://localhost:6333/dashboard |

All settings live in the root `.env`, which Docker Compose reads. The backend has no `.env` of
its own: it always runs in its container, which applies the database migrations on startup.

Transcript reminders appear in chat starting on 6 February for the previous year's Fall term,
1 July for Spring, and 1 September for Summer, in Cairo time. Summer requires a recorded
enrollment. The reminder clears once the student's report is saved. The upload flow and
storage come from KAN-76.

If `localhost` does not load on your machine, use `127.0.0.1` in the URLs above and set
`NEXT_PUBLIC_API_URL=http://127.0.0.1:8000` in `.env`.

The assistant needs two things before it can answer: a Gemini key in `LLM_API_KEY`
(free at aistudio.google.com), and the bylaws loaded once with the ingest command below.
The first question after a rebuild is slow while the embedding model downloads.

Useful commands while it runs:

```bash
docker compose logs -f backend     # follow the API logs
docker compose exec backend pytest # run the backend tests in the container
docker compose exec backend python -m scripts.ingest  # load the AI bylaws into the Vector DB
docker compose down -v             # stop and delete the local database and Vector DB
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
| `<initials>/*` | Local | `.env` | Day-to-day work: story branches from `staging`, sub-task branches from their story. |

```
HM/KAN-12-login-endpoint ─► HM/Login-Auth-and-Chat-Pipeline ───────────┐
ON/KAN-5-app-shell ──────► ON/Login-Screen-and-Two-Assistant-Chat-UI ─┴─► staging ──(release PR)──► main
```

Deploying a given environment:

```bash
docker compose -f docker-compose.yml --env-file .env.staging up -d --build
```

The live server (HTTPS, settings, automatic deployment): [docs/deployment.md](docs/deployment.md).

Milestones and Scrum meeting notes: [docs/scrum/](docs/scrum/README.md).

Full workflow, naming rules and review rotation: [CONTRIBUTING.md](CONTRIBUTING.md).

## Quality checks

```bash
# Backend (in the running container)
docker compose exec backend sh -c "ruff check . && ruff format --check . && pytest"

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


## Backup and restore

PostgreSQL backup/restore commands (local, staging, production) are documented in
[`backend/scripts/README.md`](backend/scripts/README.md#backup-and-restore-postgresql).

## Team

| Person | Area |
|---|---|
| Hassan | Login, auth and chat pipeline; registration, onboarding and student record; repo setup |
| Farha | Vector DB and retrieval |
| Omar | Login screen and two-assistant chat UI |
| Abdalla | Conversation history and API client |
| Marwa | PostgreSQL data and student records |

## License

[MIT](LICENSE)
