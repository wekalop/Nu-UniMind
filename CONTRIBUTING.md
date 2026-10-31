# Contributing to UniMind

## Branch model

| Branch | Role | Protection |
|---|---|---|
| `main` | **Production / live server.** Always deployable, always runs with `docker compose up`. | PR only, 1 approval, CI green, no force push, no direct commits. |
| `staging` | **Testing / integration.** All feature work merges here first and is tested on the staging server. | PR only, 1 approval, CI green, no force push. |

Work branches are short-lived and **always branch from `staging`**:

```
type/area-short-name
```

- `type`: `feat`, `fix`, `docs`, `chore`, `refactor`, `test`
- `area`: `web`, `assistant`, `rag`, `academics`, `db`, `auth`, `docs`, `infra`
- Examples: `feat/academics-eligibility`, `fix/auth-token-expiry`, `chore/infra-ci-cache`

### Daily flow

```bash
git checkout staging
git pull
git checkout -b feat/academics-eligibility
# ... work, commit ...
git push -u origin feat/academics-eligibility
# open a PR into staging
```

Keep your branch current with `staging` while you work:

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

- `feat(academics): add transitive prerequisite check`
- `fix(auth): reject expired tokens`
- `docs(rag): document ingestion metadata`

Small, focused commits. Each commit should build and pass tests.

## Pull requests

- Title uses the commit style: `feat(academics): add eligibility endpoint`.
- Body says **what** changed, **why**, and **how to test**, and includes `Closes #N`.
- Keep PRs under about 400 changed lines.
- Merge with a **merge commit** (keeps individual commits visible), then delete the branch.
- Every PR closes an issue. Issues carry `area:*` and `type:*` labels and the **Phase 1** milestone.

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
| `backend/app/main.py`, `backend/app/core/`, `backend/app/chat/`, `backend/app/rag/` | Hassan |
| `backend/app/vector/`, `backend/scripts/` (ingestion), `data/sources/` | Farha |
| Chat history in `backend/app/chat/`, source cards and history panel in `frontend/` | Abdalla |
| `backend/app/auth/`, `backend/app/db/`, `docker-compose.yml`, `data/synthetic/` | Marwa |
| `frontend/` | Omar |

## Environment files

- Never commit a real `.env`, `.env.staging` or `.env.production`. Only `*.example` files are tracked.
- When you add a setting, add it to **every** `*.example` file and to `backend/app/core/config.py`.

## Before you push

```bash
cd backend && ruff check . && ruff format . && pytest
cd frontend && npm run lint && npm run typecheck
```
