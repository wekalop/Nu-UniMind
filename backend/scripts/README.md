# Scripts

One-off commands run from the `backend/` folder, for example:

```bash
python -m scripts.ingest      # parse, tag, chunk and embed sources into the Vector DB (Farha)
python -m scripts.seed        # load a curriculum's catalog from data/catalog into PostgreSQL (Marwa)
```

`scripts.seed` reads one JSON file per curriculum and inserts what the database is missing, so it
is safe to run more than once. `--file` picks another file, `--dry-run` only checks it:

```bash
python -m scripts.seed --file ../data/catalog/nu-ai-2019.json --dry-run
```

Scripts reuse `app.core.config` and `app.db.session`; they never read environment variables directly.
