# Scripts

One-off commands run from the `backend/` folder, for example:

```bash
python -m scripts.ingest      # parse, tag, chunk and embed sources into the Vector DB (Farha)
python -m scripts.seed        # load synthetic students and offerings (Marwa)
```

Scripts reuse `app.core.config` and `app.db.session`; they never read environment variables directly.
