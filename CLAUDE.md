# UniMind: project context

UniMind is an AI university companion for students. A student logs in, picks an assistant, asks a question and gets a clear answer with its sources. It is a university team project (5 people) being built for Phase 1 grading.

## Product

The student chooses between two assistants with a button in the UI and can switch at any time:

1. **Academic Assistant.** Answers questions about the student's own studies. It reads the student's data (program, curriculum version, courses, grades) and searches the bylaws that apply to that student, then answers from both.
2. **Docs Assistant.** Answers questions about university procedures and document requests. It searches the procedure documents and answers from them.

The button decides the mode. There is no intent detection and no auto-routing, and a question is never answered by both assistants at once: each answer comes from one mode only.

**Answer format:** a direct answer, followed by the sources it is based on. If the retrieved sources do not cover the question, the assistant says so instead of guessing.

**Hard rules**
- The LLM answers only from what the pipeline gives it: the retrieved chunks, plus the student's data in Academic mode. It never invents rules, steps or outcomes.
- Students can only access their own record. The `student_id` always comes from the verified token, never from the request body.
- Source documents keep their version, effective date and program applicability.

**Out of scope:** advisor and staff dashboards, automatic access to university records (data is synthetic or student-supplied and clearly labelled "Sample record"), submitting requests on the student's behalf, microservices, queues, and fine-tuning.

**Phase 1 data scope:** one program (BSc Computer Science, 2023 curriculum), about 30 courses with prerequisites, three synthetic students (on track, missing a prerequisite, close to graduating), bylaw excerpts, and 3 to 5 procedure documents (transcript, enrollment certificate, withdrawal).

## Stack and architecture

Next.js + React (frontend) · FastAPI (one app, modules by folder) · PostgreSQL (users, student records, conversations) · Vector DB (bylaw and procedure chunks) · RAG · an LLM API · Docker Compose.

**Chat flow (authoritative).** This is the source of truth for how a question is answered.

1. **Log in first.** `POST /auth/login` returns a JWT. Nothing else works without a valid token.
2. The UI has two buttons, **Academic Assistant** and **Docs Assistant**, and the student can switch between them at any time. Both call the same `POST /chat` endpoint with `{ mode: "academic" | "docs", question }` and run through the same RAG pipeline. Only `mode` differs.
3. **Docs mode:** search the Vector DB for procedure documents, send the chunks to the LLM, return the answer with sources.
4. **Academic mode:**
   1. Read the student's data from PostgreSQL using the `student_id` from the token (program, curriculum version, courses, grades).
   2. Use that data to search the Vector DB for the bylaws that apply to this student.
   3. Send the question, the student data and the bylaw chunks to the LLM.
   4. Return the answer with sources.
5. The API saves the message and streams the answer to the web app, which shows source cards.

Call the vector store "Vector DB" in code, docs and UI text. Do not name a specific product in names or labels. All access goes through the `VectorStore` interface in `app/vector/`.

Retrieval: `VectorStore.search(kind, query, filters)`, where `kind` is `bylaw` or `procedure`, filtered by program and curriculum version in Academic mode.

Ingestion is a script: parse, tag (kind, program, version, effective date), chunk, embed into the Vector DB.

## Repository layout and owners

```
Nu-UniMind/
├─ frontend/                Next.js login and two-button chat   Omar (Abdalla: history sidebar)
│  └─ src/{app,components,features/{chat,academics,procedures},lib,styles}
├─ backend/
│  ├─ app/main.py           app factory, router wiring          Hassan
│  ├─ app/core/             config, logging, errors, health     Hassan
│  ├─ app/auth/             POST /auth/login, JWT, own-record   Hassan
│  ├─ app/chat/             POST /chat, conversation history    Hassan (Abdalla: history)
│  ├─ app/rag/              RAG pipeline: academic / docs modes Hassan
│  ├─ app/db/               models, session, Alembic migrations Marwa
│  ├─ app/vector/           VectorStore: ingest and search      Farha
│  ├─ scripts/              ingestion and seed scripts
│  └─ tests/<module>/       mirrors app/, each owner tests their own folder
├─ data/                    bylaws, procedure documents, synthetic students
├─ docs/                    architecture.md, diagrams.md, user-stories.md, use-case-diagram.svg
├─ docker-compose.yml       base stack: db + backend + frontend Marwa
└─ docker-compose.override.yml  local dev hot reload (auto-loaded)
```

Each backend module follows the same shape: `router.py` (HTTP endpoints only), `schemas.py`
(Pydantic request/response models), `service.py` (logic, no FastAPI imports). New routers are
registered in `app/main.py`. Modules with no HTTP endpoints (`rag`, `vector`) have no `router.py`. Settings live only in `app/core/config.py`; add new ones there and
to every `*.env.example`. Raise `AppError` (from `app/core/errors.py`) for expected failures.

## Team

| Person | Role | Big task |
|---|---|---|
| Hassan | Backend, AI | Login, auth and chat pipeline: repo setup, API contract with mock responses, `POST /auth/login`, token verification, own-record rule, `POST /chat`, RAG pipeline with mode routing, LLM client and prompt builder, streaming and saving, hardening. |
| Farha | AI, backend | Vector DB and retrieval: choose and run the Vector DB, `VectorStore.search` stub then the real version with filters, bylaws and procedure guides, ingestion, tagging, embeddings, versioning, retrieval test set. |
| Omar | Frontend | Login screen and two-assistant chat UI: Next.js shell and theme, login screen, token handling and protected routes, chat layout, assistant switch, streaming answers, source cards, loading and error states, phone layout and accessibility. |
| Abdalla | Frontend, backend | Conversation history and API client: `GET /conversations` and `GET /conversations/{id}`, titles, rename and delete, OpenAPI contract and typed client with Omar, history sidebar, reopening a conversation, contract test. |
| Marwa | Database, backend | PostgreSQL data and student records: Compose for PostgreSQL, schema and migrations, credentials table, seed data with three synthetic students, `getStudentData` stub then the real version, conversation and message repository functions, record loader, backup and restore. |

Each owner ships a **stub with the right shape first** (fixed data), so nobody waits; the real version replaces it later.

## Domain model (class diagram summary)

**PostgreSQL**
- `Program` (name, totalCredits) → `Curriculum` (version, effectiveFrom) ↔ `Course` (code, title, credits). `Course` has self-referencing prerequisites.
- `Student` (studentNo, name, email, passwordHash, isSynthetic) → follows one `Curriculum`; has `Enrollment`s (term, grade, status), each for one `Course`.
- `Student` → `Conversation` (mode: `academic` | `docs`) → `Message` (role, content, sources).

**Vector DB**
- `Document` (title, kind `bylaw` | `procedure`, program, version, effectiveDate) → `DocumentChunk` (text, embedding, page).

**Services**
- `ChatApi.postChat(token, mode, question)` verifies the token with `AuthService`, then calls `RagPipeline.answer(question, mode, studentId)`.
- `RagPipeline` reads `StudentRepository` (Academic mode only), searches `VectorStore`, and asks `LlmClient`.

## Phase 1 grading requirements

1. A working demo.
2. GitHub Issues and a GitHub Project board in active use.
3. Meaningful individual code contributions from every member, with clear commit messages.
4. A branch per feature or fix, with clean merges.

**Demo script (5 steps)**
1. Log in as a synthetic student. The chat opens with the Academic Assistant and Docs Assistant buttons.
2. Switch to **Academic Assistant** and ask "Can I take Machine Learning next semester?". The pipeline reads the student's courses and grades, searches the bylaws for their curriculum, and answers.
3. Show the answer's source cards: the bylaw passages it used, with version.
4. Switch to **Docs Assistant** and ask "How do I request an official transcript?". The answer gives the documented steps.
5. Show the source cards for the procedure document it used.

## Git conventions

- Two long-lived branches: `main` = production (live server, `.env.production`) and `staging` = testing (staging server, `.env.staging`). Both are protected: a pull request is required, with 1 approval, CI green and no force push. `main` must always run with `docker compose up`.
- Work starts from `staging` and merges back into `staging`. Releases are a PR `staging` → `main`, then a `vX.Y.Z` tag. Hotfixes branch from `main` and are merged back into `staging`. Full details in `CONTRIBUTING.md`.
- Branches: story branches are `<initials>/<Story-Name>`, created from `staging` (example: `HM/Login-Auth-and-Chat-Pipeline`). Sub-task branches are `<initials>/<sub-task-or-ticket>`, created from the story branch (example: `ON/KAN-5-app-shell`). Sub-tasks merge into their story branch, and the story merges into `staging`.
- Commits: `type(area): imperative summary`. Areas: `web`, `assistant`, `rag`, `db`, `auth`, `docs`, `infra`. Example: `feat(rag): add docs mode retrieval`.
- Pull requests: same title style. The body says what changed, why, and how to test, and includes `Closes #N`. Keep them under about 400 changed lines. Merge with a merge commit, so individual commits stay visible, then delete the branch.
- Every pull request closes an issue. Issues carry `area:*` and `type:*` labels and a milestone (Foundation, Core flow, Polish and release).
- Project board columns: Backlog → Ready → In progress (max 2 per person) → In review → Done.
- Review rotation: Farha reviews Hassan, Marwa reviews Farha, Abdalla reviews Marwa, Omar reviews Abdalla, Hassan reviews Omar.

## UI design (Nile University theme)

Sample screens: Login, Chat with the Academic Assistant / Docs Assistant switch, Mobile chat, Answer with source cards, Conversation history.

| Token | Value | Use |
|---|---|---|
| navy | `#001751` | sidebar, headings, user chat bubbles |
| blue | `#137AC0` | primary buttons, links |
| sky | `#A5DBF5` / tint `#EAF6FD` | in-progress, highlights, chips |
| gold | `#FFC738` / tint `#FFF6DC` | next step, active marker, Sample record badge |
| ink | `#313131` · muted `#5B6475` · line `#DDE3EC` · ground `#F5F7FB` | text and surfaces |
| status | complete `#1E7B4F` on `#E3F3EA` · in progress `#0B5A8E` on `#EAF6FD` · remaining `#3D4657` on `#EEF1F6` · unresolved `#A4410E` on `#FDEBDD` | always icon plus label, never colour alone |

- Fonts: Poppins (UI) and IBM Plex Mono (course codes).
- Radii: 10–20px. Touch targets are at least 44px.
- Do not use the NU logo. The app uses its own "U" mark on a gold square.

## Reference artifacts (claude.ai, private to Hassan)

- Build plan: https://claude.ai/artifact/QeJpgdqUMqG3mdJZcuqod6
- Phase 1 plan and diagrams: https://claude.ai/artifact/5v1a1B7AoD7NaGacKCer32
- UI design canvas: https://claude.ai/artifact/Dtoqv97HcXQCfKfjo1mG1j
