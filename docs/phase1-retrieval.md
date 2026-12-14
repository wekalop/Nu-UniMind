# Phase 1 retrieval guide

The ingestion command reads `data/sources/bylaws/nu-ai-bylaws-2019.pdf`, cleans each
page, splits it into chunks, embeds them locally, and stores them in the Vector DB.
Search embeds the question with the same model and returns passages with citations.

## Run

Install from the repo root with `pip install -e "./backend[dev]"`, then enter `backend/`.
Use the root `.env` for `VECTOR_DB_URL`, `VECTOR_DB_API_KEY`, `VECTOR_DB_COLLECTION`,
`EMBEDDING_MODEL` and `EMBEDDING_DIM`. Existing database connection settings are unchanged:
Docker uses the `db` hostname; running Python locally needs `localhost`.

Local backend settings always load the repository-root `.env`, regardless of the current
working directory. Docker and CI continue to supply environment variables, which take
precedence over the file.

Phase 1 supports only `EMBEDDING_MODEL=intfloat/multilingual-e5-small` with
`EMBEDDING_DIM=384`. Both settings must keep these values; unsupported combinations
are rejected before model loading or collection creation. Supporting another model
requires an adapter change and re-ingestion.

`VECTOR_DB_URL` is required. For a local server without authentication, use
`VECTOR_DB_URL=http://localhost:6333` and leave `VECTOR_DB_API_KEY` empty.
Authenticated deployments still require their valid API key.

```powershell
python -m scripts.ingest --dry-run
python -m scripts.ingest
python -m scripts.retrieval "Machine Learning prerequisites" --program bsc-ai --curriculum-version 2019
```

## Additional program documents

`python -m scripts.ingest --all --dry-run` checks all six PDFs. Use
`python -m scripts.ingest --all` to upload them to the configured Vector DB, or pass source keys
to ingest only selected PDFs. `python -m scripts.ingest --help` lists the keys. With no
arguments, ingestion still processes only the AI 2019 bylaw.

The Biomedical Informatics and Computer Science bylaws use `bsc-bi / 2018` and
`bsc-cs / 2017` respectively. Search them by passing those program and curriculum filters.
The three specifications use the separate `program_specification` kind so they stay out of
bylaw searches. Their `22-23` version records the visible publication label, and their
curriculum and effective date are unset. The Biomedical Informatics and Computer Science
specifications contain older text underneath the visible page 2 labels. Ingestion strips
those specific stale lines. The rest of the page, including the CS approval date, is retained.

```powershell
python -m scripts.retrieval "Program objectives" --kind program_specification --document-id nu-itcs-cs-specification
```

The local runtime uses FastEmbed/ONNX, without PyTorch or an embedding API key.
Running Python locally downloads the model on first use. Docker downloads and loads
it during the backend image build, as `appuser`, into
`/home/appuser/.cache/fastembed`. The running container uses the same cache, so its
first question does not need to download the model. Rebuild with
`docker compose build backend`, then apply it with `docker compose up -d backend`.
The first build needs internet access and takes longer; the model still loads into
memory when the backend first uses it.

Use a new collection when changing embedding
runtimes; the local settings were migrated to a separate collection ending in `_onnx`.
The previous collection remains untouched. Payloads include the `:onnx` model identifier
so searches cannot silently use the earlier runtime's vectors.

## Important functions and values

| Function | Purpose |
|---|---|
| `extract_pages(path, header_patterns)` | Extract and clean text, applying source-specific headers passed from ingestion metadata. Skip blank/unreadable pages with warnings, retain original page numbers, and fail if no readable pages remain. Scanned pages still need OCR/manual review. |
| `chunk_pages(pages, metadata)` | Respect section boundaries configured in source metadata, keep section titles on continuation chunks, and preserve page citations. Different course sections are not combined. Documents without a section pattern use ordinary page-based splitting. |
| `get_embeddings()` | Load multilingual E5 through the local ONNX runtime once per process. Prefix passages with `passage: ` and questions with `query: `. |
| `VectorStore.ingest(chunks)` | Embed and validate one document/version, upload it, then remove stale chunks for that same document/version. Other documents and versions remain stored. A failed embedding/upload does not trigger stale-chunk deletion. |
| `VectorStore.search(kind, query, filters)` | Retrieve a candidate pool within program/curriculum scope. When the question contains a complete section title, prioritize that section; otherwise keep semantic ordering. The reported score remains cosine similarity, not answer confidence or the only ranking criterion. |

The starting settings are **800 characters per chunk**, **120 target overlap**,
**384 embedding dimensions**, **32 texts per embedding batch**, and **top 3 results**.
The supplied PDF has 50 pages. The dry run reports the current chunk count.
Section recognition and its starting marker are configured in source metadata, not
question-specific rules. For this bylaw, course boundaries are recognized only inside
the course descriptions; preceding tables and rules retain page-based splitting. Section context continues onto the next readable page, but is reset after skipped pages.

## Curriculum selection and scope

Use the student's saved program and curriculum, supplied by the chat pipeline.
A student following the 2019 curriculum keeps that curriculum even when a newer
curriculum applies to new cohorts. There is currently one document edition per
curriculum; there are no amendments within a curriculum, so no date-based latest-version
selection is applied. The document version remains available for citations/filtering.
The exact effective date of the source is unknown and is not invented.

Run `python -m pytest`, `python -m ruff check .` and `python -m ruff format --check .`.
Vector tests use in-memory storage and deterministic embeddings, without model downloads.
The shared backend suite also contains PostgreSQL tests; CI provides that database.

Commands print their results and create no reports or JSON data files. Catalog
extraction, transcript parsing and answer generation are outside this baseline.
The existing chat pipeline still needs to call `VectorStore.search`.
