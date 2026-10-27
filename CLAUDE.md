# UniMind: project context

UniMind is an AI university companion for students. A student asks questions in one chat and gets clear answers with sources and practical next steps. It is a university team project (5 people) being built for Phase 1 grading.

## Product

Two main features behind one conversational interface:

1. **Personal Academic Assistant** (entry point "My Academics"). Advising, graduation audit and what-if simulation are *capabilities* of this one feature, not separate modules.
   - **Advising:** course eligibility (prerequisites, co-requisites, credit limits), simple course suggestions with reasons, and "conditional" results when eligibility depends on an in-progress course. Eligibility is separate from offerings and seat availability.
   - **Graduation audit:** completed, in-progress and remaining credits; core courses, elective groups, GPA, internship and graduation project; no double counting; flags missing records and unresolved equivalencies.
   - **What-if:** baseline plan, postponing one course, and summer versus no summer. It checks the whole sequence before reporting a delay, because a prerequisite chain alone does not prove a delay. It states its assumptions, gives no completion date when offerings are unknown, and **never modifies the actual record or baseline**.
2. **University Procedures Assistant** (entry point "University Procedures"). Searches service guides and explains document requests step by step. An answer covers the service and its conditions, required documents, ordered steps, the form, office or portal link, and fees, deadlines and processing times **only when documented**. It cites the source and flags missing or conflicting details. It can also ask one short clarifying question. It guides only and never submits requests.

Cross-feature questions are answered together in one reply. Example: "What happens if I withdraw, and how do I submit the request?"

**Answer format, required:** direct response, reason, next step, sources, and any assumptions or missing information.

**Hard rules**
- The LLM never invents rules, steps or outcomes.
- Academic calculations are done by plain Python rules, never by the LLM.
- Students can only access their own record.
- Source documents keep their version, effective date and curriculum applicability.

**Out of scope:** advisor and staff dashboards, automatic access to university records (data is synthetic or student-supplied and clearly labelled "Sample record"), submitting requests, extra scenario types, microservices, queues, a separate vector database, and fine-tuning.

**Phase 1 data scope:** one program (BSc Computer Science, 2023 curriculum), about 30 courses with prerequisites and offerings, three synthetic students (on track, missing a prerequisite, close to graduating), bylaw excerpts, and 3 to 5 service guides (transcript, enrollment certificate, withdrawal).

## Stack and architecture

Next.js + React (web) · FastAPI (one app, modules by folder) · PostgreSQL + pgvector (records and vectors in one DB) · RAG · an LLM API · Docker Compose.

Request flow:
1. The web app sends `POST /chat` with a JWT.
2. The API verifies the student.
3. The Assistant Core finds the intent (academic, procedure, or both) and loads the conversation and student context.
4. It calls tools: `search_bylaws`, `search_procedures`, `check_eligibility`, `suggest_courses`, `run_audit`, `simulate`.
5. The LLM writes the answer from the tool results only.
6. The answer streams back with source cards and, when useful, a checklist or plan card.

Knowledge service: `retrieve(collection, query, filters)`, where the collections are `bylaws` and `procedures`, filtered by program and curriculum version.

Ingestion is a script: parse, tag (type, applicability, version, effective date), chunk, embed into pgvector.

## Repository layout and owners

```
Nu-UniMind/
├─ frontend/                Next.js workspace and chat          Omar (Abdalla: checklist/plan cards)
│  └─ src/{app,components,features/{chat,academics,procedures},lib,styles}
├─ backend/
│  ├─ app/main.py           app factory, router wiring          Hassan
│  ├─ app/core/             config, logging, errors, health     Hassan
│  ├─ app/assistant/        intent handling, agent, tools       Hassan
│  ├─ app/knowledge/        ingestion, retrieval, procedures    Farha
│  ├─ app/academics/        eligibility, audit, planning        Abdalla
│  ├─ app/auth/             student login, own-record rule      Marwa
│  ├─ app/db/               models, session, Alembic migrations Marwa
│  ├─ scripts/              ingestion and seed scripts
│  └─ tests/<module>/       mirrors app/, each owner tests their own folder
├─ data/                    sources, synthetic students, reviewed examples
├─ docs/                    architecture.md, diagrams.md (Mermaid)
├─ infra/postgres/          DB init (enables pgvector)
├─ docker-compose.yml       base stack: db + api + web           Marwa
└─ docker-compose.override.yml  local dev hot reload (auto-loaded)
```

Each backend module follows the same shape: `router.py` (HTTP endpoints only), `schemas.py`
(Pydantic request/response models), `service.py` (logic, no FastAPI imports). New routers are
registered in `app/main.py`. Settings live only in `app/core/config.py`; add new ones there and
to every `*.env.example`. Raise `AppError` (from `app/core/errors.py`) for expected failures.

## Team

| Person | Role | Big task |
|---|---|---|
| Hassan | Backend, AI | Conversational Assistant Core: API skeleton and contract, `/chat` streaming, intent handling, tool registry, answer format, follow-ups reusing context. Also repo setup. |
| Farha | AI, backend | Knowledge Base and University Procedures: curated sources, ingestion, the two retrieval collections, procedure answers, `/procedures` service list, retrieval test set, README and demo script. |
| Omar | Frontend | Student Workspace: Next.js shell, login, workspace with two entry points and a single chat, chat with streaming and source cards, University Procedures page, OpenAPI client. |
| Abdalla | Frontend, backend | Academic Engine and Planning Cards: eligibility, suggestions, audit, baseline plan and `simulate`, endpoints, requirement checklist card and plan comparison card, reviewed example tests. |
| Marwa | Database, backend | Data Foundation and Access: schema and migrations, student-record structure, synthetic students, offerings, source versioning tables, plans and scenarios, student login (JWT), own-record rule, data access functions. |

Each owner ships a **stub with the right shape first** (fixed data), so nobody waits; the real version replaces it later.

## Domain model (class diagram summary)

- `Student` (studentNo, gpa, isSynthetic) → follows one `Curriculum`; has `Enrollment`s (term, grade, status), `RecordedException`s, one `BaselinePlan`, `Scenario`s (kind, params, result, assumptions), and `Conversation`s → `Message`s (role, content, sources).
- `Program` → `Curriculum` (version, effectiveFrom) → `Requirement` (type, group, minCredits) ↔ `Course` (code, title, credits). `Course` has self-referencing prerequisites and `Offering`s (term, confirmed).
- `Document` (title, kind bylaw|procedure, applicability, version, effectiveDate) → `DocumentChunk` (text, embedding, page), plus `ServiceEntry` (title, category, formUrl) for the browsable service list.
- Services: `AssistantCore.answer()` calls `AcademicEngine` (checkEligibility, suggestCourses, runAudit, simulate) and `KnowledgeService` (ingest, retrieve). AcademicEngine only *writes* `Scenario`s.

## Phase 1 grading requirements

1. A working demo.
2. GitHub Issues and a GitHub Project board in active use.
3. Meaningful individual code contributions from every member, with clear commit messages.
4. A branch per feature or fix, with clean merges.

**Demo script (6 steps)**
1. Sign in as a synthetic student. The workspace shows My Academics, University Procedures, and the chat.
2. "Can I take Machine Learning next semester?" gets a conditional answer with the missing prerequisite and a cited rule.
3. "Do I need it to graduate?" is answered from the audit, with a checklist and the same context.
4. "What if I postpone Probability?" gets a plan card comparing against the baseline, with assumptions.
5. University Procedures, then the service list, then Official transcript, gives steps, a form link and the source.
6. "What happens if I withdraw, and how do I submit the request?" combines both features in one answer.

## Git conventions

- Two long-lived branches: `main` = production (live server, `.env.production`) and `staging` = testing (staging server, `.env.staging`). Both are protected: a pull request is required, with 1 approval, CI green and no force push. `main` must always run with `docker compose up`.
- Work branches start from `staging` and merge back into `staging`. Releases are a PR `staging` → `main`, then a `vX.Y.Z` tag. Hotfixes branch from `main` and are merged back into `staging`. Full details in `CONTRIBUTING.md`.
- Branches: `type/area-short-name`, where type is `feat`, `fix`, `docs` or `chore`. Example: `feat/academics-eligibility`.
- Commits: `type(area): imperative summary`. Areas: `web`, `assistant`, `rag`, `academics`, `db`, `auth`, `docs`, `infra`. Example: `feat(academics): add transitive prerequisite check`.
- Pull requests: same title style. The body says what changed, why, and how to test, and includes `Closes #N`. Keep them under about 400 changed lines. Merge with a merge commit, so individual commits stay visible, then delete the branch.
- Every pull request closes an issue. Issues carry `area:*` and `type:*` labels and the "Phase 1" milestone.
- Project board columns: Backlog → Ready → In progress (max 2 per person) → In review → Done.
- Review rotation: Farha reviews Hassan, Marwa reviews Farha, Abdalla reviews Marwa, Omar reviews Abdalla, Hassan reviews Omar.

## UI design (Nile University theme)

Sample screens: Login, Setup (add your record, or use a sample, or skip to procedures), Home, Chat, Mobile chat, Graduation audit, What-if, Services list, Procedure (transcript), Cross-feature answer.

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
