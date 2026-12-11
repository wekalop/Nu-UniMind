# Contributing to UniMind

## Branch model

| Branch | Role | Protection |
|---|---|---|
| `main` | **Production / live server.** Always deployable, always runs with `docker compose up`. | PR only, 1 approval, CI green, no force push, no direct commits. |
| `staging` | **Testing / integration.** All feature work merges here first and is tested on the staging server. | PR only, 1 approval, CI green, no force push. |

Work happens on short-lived story and sub-task branches:

| Branch | Name | Created from | Merges into |
|---|---|---|---|
| Story | `<initials>/<Story-Name>`, e.g. `HM/Login-Auth-and-Chat-Pipeline` | `staging` | `staging` |
| Sub-task | `<initials>/<sub-task-or-ticket>`, e.g. `ON/KAN-5-app-shell` | its story branch | its story branch |

### Daily flow

```bash
git checkout HM/Login-Auth-and-Chat-Pipeline
git pull
git checkout -b HM/KAN-12-login-endpoint
# ... work, commit ...
git push -u origin HM/KAN-12-login-endpoint
# open a PR into the story branch; when the story is done, open a PR from it into staging
```

Keep your story branch current with `staging` while you work:

```bash
git fetch origin
git merge origin/staging
```

### Releasing to production

1. `staging` is tested on the staging server.
2. Open a PR **`staging` → `main`** titled `chore(release): vX.Y.Z`.
3. After approval, merge with a merge commit and tag the release:
   ```bash
   git checkout main && git pull
   git tag -a vX.Y.Z -m "Release vX.Y.Z"
   git push origin vX.Y.Z
   ```

### Hotfixes

Urgent production bugs branch from `main` as `fix/area-short-name`, merge into `main`, and then
`main` is merged back into `staging` so the fix is not lost.

## Commits

```
type(area): imperative summary
```

- `feat(rag): add docs mode retrieval`
- `fix(auth): reject expired tokens`
- `docs(rag): document ingestion metadata`

Small, focused commits. Each commit should build and pass tests.

## Pull requests

- Title uses the commit style: `feat(rag): add docs mode retrieval`.
- Body says **what** changed, **why**, and **how to test**, and includes `Closes #N`.
- Keep PRs under about 400 changed lines.
- Merge with a **merge commit** (keeps individual commits visible), then delete the branch.
- Every PR closes an issue. Issues carry `area:*` and `type:*` labels and a milestone (Foundation, Core flow, Polish and release).

### Review rotation

| Author | Reviewer |
|---|---|
| Hassan | Farha |
| Farha | Marwa |
| Marwa | Abdalla |
| Abdalla | Omar |
| Omar | Hassan |

## Project board

Backlog → Ready → In progress (max 2 per person) → In review → Done

## Code ownership

Each owner ships a **stub with the right shape first** (fixed data), so nobody waits; the real
version replaces it later. Tests live in `backend/tests/<module>/`, mirroring `backend/app/<module>/`.

| Folder | Owner |
|---|---|
| `backend/app/main.py`, `backend/app/core/`, `backend/app/auth/`, `backend/app/assistant/chat/`, `backend/app/assistant/rag/`, `backend/app/catalog/`, `backend/app/records/`, registration and onboarding screens in `frontend/` | Hassan |
| `backend/app/assistant/vector/`, ingestion scripts, the Vector DB entry in `docker-compose.yml`, `data/sources/` | Farha |
| History endpoints in `backend/app/conversations/`, typed API client and history sidebar in `frontend/` | Abdalla |
| `backend/app/db/`, the PostgreSQL entry in `docker-compose.yml`, `data/synthetic/` | Marwa |
| `frontend/` | Omar |

## Environment files

- Never commit a real `.env`, `.env.staging` or `.env.production`. Only `*.example` files are tracked.
- When you add a setting, add it to **every** `*.example` file and to `backend/app/core/config.py`.

## Before you push

```bash
cd backend && ruff check . && ruff format . && pytest
cd frontend && npm run api:check && npm run lint && npm run typecheck
```

When a backend route or schema changes, regenerate the typed client and commit the result:

```bash
cd frontend && npm run api:generate
```
