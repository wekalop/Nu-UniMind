# Farha Phase 1 retrieval guide

Phase 1 covers one task: ingest the AI bylaws and retrieve relevant passages with
source pages. The PDF is in `data/sources/bylaws/nu-ai-bylaws-2019.pdf`. Its labels are defined
in the ingestion command: program `bsc-ai`, curriculum `2019`, document version `2019`.
The exact effective date is unknown and remains empty. There are no JSON data files
or generated reports for this feature.

## Run

Use the single root `.env` for Python and Docker. It contains `QDRANT_URL`,
`QDRANT_API_KEY`, `QDRANT_COLLECTION`, `EMBEDDING_MODEL` and `EMBEDDING_DIM`.
The API key is a Qdrant database key with write access. Embeddings run locally;
no OpenAI key is needed.

From the repo root:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -e "./backend[dev]"
cd backend

# Check the PDF without uploading anything.
python -m scripts.ingest --dry-run

# Embed and upload to Qdrant Cloud.
python -m scripts.ingest

# Search the uploaded AI bylaws.
python -m scripts.retrieval "What is the prerequisite for Machine Learning?" --program bsc-ai --curriculum-version 2019 --version 2019

# An unsupported curriculum should return no passages.
python -m scripts.retrieval "Machine Learning prerequisites" --program bsc-ai --curriculum-version 2023
```

The commands print results and create no output files. Search prints passage text,
similarity score, document title, page and version. Arabic uses JSON Unicode escapes
so Windows terminals can display it safely. This is retrieved evidence, not a generated
answer; Hassan's chat pipeline still needs to connect to it.

## Flow

```mermaid
flowchart LR
    PDF[AI bylaws PDF] --> P[Read and clean each page]
    P --> C[Split into chunks]
    C --> E[Local passage embeddings]
    E --> DB[(Qdrant Cloud)]
    Q[Question] --> QE[Local query embedding]
    QE --> S[Search with program and curriculum filters]
    DB --> S
    S --> R[Passages with source pages]
```

## Important functions

| Function | Purpose |
|---|---|
| `extract_pages(path)` | Reads selectable text and keeps 1-based page numbers. Arabic pages use layout extraction and bidi reordering to preserve reading order and numbers. Empty pages stop ingestion for review. |
| `chunk_pages(pages, metadata)` | Splits each page separately and attaches its labels and citation. Stable chunk IDs prevent duplicate uploads of identical input. |
| `get_embeddings()` | Loads the multilingual E5 model once per process, on CPU. Uses `passage: ` for document text and `query: ` for questions. |
| `VectorStore.from_settings()` | Connects to Qdrant Cloud using the root settings. |
| `VectorStore.ingest(chunks)` | Creates/checks the collection, embeds chunks and upserts them in batches. |
| `VectorStore.search(kind, query, filters)` | Returns the best matching passages. Bylaws require program and curriculum filters, with no fallback to another curriculum. |

## Numbers

| Setting | Value and reason |
|---|---|
| Source | 50 PDF pages, producing 191 chunks. |
| Chunk size | Maximum 800 characters, not tokens. |
| Overlap | Target 120 characters between neighboring chunks on the same page. |
| Embeddings | `intfloat/multilingual-e5-small`, producing 384-dimensional vectors for Arabic and English text. The same model embeds documents and questions. |
| Batch size | 32 chunks per embedding/upload batch. |
| Search | Top 3 passages by default; `--limit` changes this, up to 20. |
| Similarity | Cosine similarity compares vector directions. Its score is not answer confidence. |

The model downloads on the first real run and is cached locally. Qdrant stores the
vectors and source text in Cloud. The filters are stored as searchable metadata.
An unrelated question can still return similar passages; the answer pipeline must
check whether they actually support an answer.

## Demo and checks

Show a search result, open its cited PDF page, then try the unsupported curriculum.
In the real chat pipeline, the student's program/curriculum must come from their
saved record. Results provide `text`, `title`, `page`, `version` and `document_id`.
The methods are synchronous; an async API should call them in a worker thread.

Run `python -m pytest` and `python -m ruff check .` from `backend/`. Tests use
in-memory Qdrant and deterministic test vectors, without Cloud access or model downloads.
They cover citations, duplicate prevention, filters and Arabic PDF number extraction.

Catalog extraction, retrieval evaluation reports, other programs and transcript
parsing are deferred. The existing chat endpoint remains a mock.
