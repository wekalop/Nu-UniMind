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
