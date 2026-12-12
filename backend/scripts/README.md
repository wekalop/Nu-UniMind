# Scripts

One-off commands run from the `backend/` folder, for example:

```bash
python -m scripts.ingest        # parse, tag, chunk and embed sources into the Vector DB (Farha)
python -m scripts.seed          # load a curriculum's catalog from data/catalog into PostgreSQL (Marwa)
python -m scripts.seed_samples  # load the three sample students from data/synthetic into PostgreSQL (Marwa)
```

`scripts.seed` reads one JSON file per curriculum and inserts what the database is missing, so it
is safe to run more than once. `--file` picks another file, `--dry-run` only checks it:

```bash
python -m scripts.seed --file ../data/catalog/nu-ai-2019.json --dry-run
```

`scripts.seed_samples` loads `data/synthetic/sample-students.json` (three clearly labelled sample
students). It matches on `student_no`, so it is safe to run more than once. Run `scripts.seed`
first so the curriculum and courses exist.

```bash
python -m scripts.seed_samples --dry-run
python -m scripts.seed_samples
```

Scripts reuse `app.core.config` and `app.db.session`; they never read environment variables directly.

## Backup and restore (PostgreSQL)

Run these from the repository root. They use the `db` container and the Postgres
settings already configured for that environment (`POSTGRES_USER` / `POSTGRES_DB`).

### Backup

```bash
docker compose exec -T db sh -lc 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > unimind.backup
```

This creates a custom-format dump file (`unimind.backup`) on your machine.

### Restore

Restore into an existing (empty or target) database. This is destructive for
conflicting data, so only run it when you intend to replace the target DB
contents.

```bash
docker compose exec -T db sh -lc 'pg_restore --clean --if-exists --no-owner --no-privileges -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < unimind.backup
```

If you need a clean local database first (this deletes local DB/Vector volumes):

```bash
docker compose down -v
docker compose up --build
```

Then run the restore command again after the `db` service is healthy.

### Staging / production

Use the same commands with the environment compose file and env file, for example:

```bash
docker compose -f docker-compose.yml --env-file .env.staging exec -T db sh -lc 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > unimind-staging.backup
```

Do not commit backup files or `.env*` secrets.
