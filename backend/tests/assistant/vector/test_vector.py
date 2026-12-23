from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from langchain_core.embeddings import Embeddings
from qdrant_client import QdrantClient

from app.assistant.vector.ingestion import CHUNK_SIZE, chunk_pages, extract_pages, read_procedure
from app.assistant.vector.schemas import DocumentMetadata, SearchFilters
from app.assistant.vector.service import LocalEmbeddings, VectorStore, get_embeddings
from app.core.config import Settings
from scripts.ingest import METADATA


class TestEmbeddings(Embeddings):
    __test__ = False

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return [1.0, 0.0] if "learning" in text.lower() else [0.0, 1.0]


def make_chunks(**changes):
    data = {
        "document_id": "test-bylaws",
        "title": "Test bylaws",
        "kind": "bylaw",
        "program": "ai",
        "curriculum_version": "2019",
        "version": "2019",
        "source_file": "test.pdf",
    }
    data.update(changes)
    return chunk_pages(
        [(7, "Machine learning requires introductory AI.")], DocumentMetadata(**data)
    )


@pytest.fixture
def store():
    client = QdrantClient(":memory:")
    store = VectorStore(client, TestEmbeddings(), "test", dimension=2, embedding_model="test")
    store.ingest(make_chunks())
    yield store
    client.close()


def test_retrieval_returns_evidence_and_reingestion_is_idempotent(store):
    store.ingest(make_chunks())
    assert store.client.count("test", exact=True).count == 1
    results = store.search(
        "bylaw", "learning", SearchFilters(program="ai", curriculum_version="2019")
    )
    assert len(results) == 1
    assert results[0].page == 7
    assert results[0].title == "Test bylaws"
    assert results[0].version == "2019"
    assert results[0].score == pytest.approx(1)
    assert "requires" in results[0].text


def test_markdown_procedure_preserves_form_link_and_replaces_its_passage(store, tmp_path):
    path = tmp_path / "petitions.md"
    url = "https://forms.example.edu/petition?version=1&language=en"
    path.write_text(f"# Petition Request\n\n1. Open the [form]({url}).\n2. Attach a PDF.")
    passage = read_procedure(path)
    store.ingest([passage])
    path.write_text(f"# Petition Request\n\n1. Open the [form]({url}).\n2. Attach one PDF.")
    updated = read_procedure(path)
    store.ingest([updated])

    (result,) = store.search("procedure", "How do I submit a Petition Request?")
    assert result.chunk_id == passage.chunk_id == updated.chunk_id
    assert result.source_url == url
    assert "Attach one PDF" in result.text
    assert url not in result.text


@pytest.mark.parametrize(
    "filters",
    [
        {"program": "cs", "curriculum_version": "2019"},
        {"program": "ai", "curriculum_version": "2023"},
        {"program": "ai", "curriculum_version": "2019", "version": "missing"},
    ],
)
def test_wrong_scope_never_falls_back(store, filters):
    assert store.search("bylaw", "learning", filters) == []


def test_kind_isolation_and_old_versions_are_preserved(store):
    store.ingest(make_chunks(version="2020", curriculum_version="2020"))
    assert store.client.count("test", exact=True).count == 2
    assert store.search("procedure", "learning") == []
    old = store.search("bylaw", "learning", {"program": "ai", "curriculum_version": "2019"})
    assert len(old) == 1 and old[0].version == "2019"
    store.ingest(
        make_chunks(
            document_id="procedure", kind="procedure", program=None, curriculum_version=None
        )
    )
    assert len(store.search("procedure", "learning")) == 1
    store.ingest(
        make_chunks(
            document_id="specification",
            kind="program_specification",
            curriculum_version=None,
            version="22-23",
        )
    )
    assert store.search("bylaw", "learning", {"program": "ai", "curriculum_version": "2019"}) == old
    specifications = store.search("program_specification", "learning", {"program": "ai"})
    assert [result.document_id for result in specifications] == ["specification"]


@pytest.mark.parametrize("filters", [None, {}, {"program": "ai"}])
def test_bylaw_search_rejects_missing_scope(store, filters):
    with pytest.raises(ValueError, match="requires program"):
        store.search("bylaw", "learning", filters)


def test_bad_query_filter_and_dimension_are_rejected(store):
    with pytest.raises(ValueError):
        store.search("bylaw", " ", {"program": "ai", "curriculum_version": "2019"})
    with pytest.raises(ValueError):
        store.search("procedure", "learning", {"curriculm_version": "2019"})
    with pytest.raises(ValueError, match="dimension"):
        VectorStore(store.client, TestEmbeddings(), "test", dimension=3).prepare_collection()
    with pytest.raises(ValueError, match="no chunks"):
        store.ingest([])


def test_embedding_model_filter_prevents_mixing_vector_spaces(store):
    other = VectorStore(store.client, TestEmbeddings(), "test", 2, "another-model")
    assert other.search("bylaw", "learning", {"program": "ai", "curriculum_version": "2019"}) == []


SOURCE = Path(__file__).resolve().parents[4] / "data/sources/bylaws/nu-ai-bylaws-2019.pdf"


def test_real_pdf_preserves_arabic_numbers_and_citations():
    pages = extract_pages(SOURCE, METADATA.header_patterns)
    assert len(pages) == 50

    assert "136" in dict(pages)[11]
    assert "613" not in dict(pages)[11]
    metadata = METADATA.model_copy(update={"document_id": "ai"})
    chunks = chunk_pages(pages, metadata)
    assert {chunk.page for chunk in chunks} == set(range(1, 51))
    assert all(0 < len(chunk.text) <= CHUNK_SIZE for chunk in chunks)
    assert [c.chunk_id for c in chunks] == [c.chunk_id for c in chunk_pages(pages, metadata)]
    course_chunks = [c for c in chunks if c.text.startswith("AIS 301:")]
    assert any(c.page == 40 and "Prerequisites: AIS 201" in c.text for c in course_chunks)
    assert any(c.page == 41 for c in course_chunks)
    assert all("CSCI 451:" not in c.text for c in course_chunks)


def test_reingestion_replaces_changed_text_but_keeps_other_sources(store):
    old = make_chunks()[0]
    store.ingest(make_chunks(document_id="another-source"))
    store.ingest(make_chunks(version="another-version"))
    metadata = DocumentMetadata.model_validate(old.model_dump())
    updated = chunk_pages([(7, "Updated academic policy.")], metadata)
    store.ingest(updated)
    assert store.client.count("test", exact=True).count == 3
    assert store.client.retrieve("test", ids=[old.chunk_id]) == []
    assert (
        store.client.retrieve("test", ids=[updated[0].chunk_id])[0].payload["text"]
        == updated[0].text
    )


def test_embedding_failure_keeps_existing_chunks(store):
    class InvalidEmbeddings(TestEmbeddings):
        def embed_documents(self, texts):
            return [[1.0] for _ in texts]

    old = make_chunks()[0]
    store.embeddings = InvalidEmbeddings()
    with pytest.raises(ValueError, match="dimension"):
        store.ingest(make_chunks())
    assert store.client.retrieve("test", ids=[old.chunk_id])


def test_upload_failure_does_not_delete_old_chunks(store, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("Upload failed")

    old = make_chunks()[0]
    monkeypatch.setattr(store.client, "upsert", fail)
    with pytest.raises(RuntimeError, match="Upload failed"):
        store.ingest(make_chunks())
    assert store.client.retrieve("test", ids=[old.chunk_id])


def test_blank_pages_are_skipped_without_changing_page_numbers(monkeypatch, caplog):
    pages = ["CITY GUIDE\nFirst section", "", "CITY GUIDE\nLast section"]
    reader = SimpleNamespace(
        pages=[SimpleNamespace(extract_text=lambda text=text, **kwargs: text) for text in pages]
    )
    monkeypatch.setattr("app.assistant.vector.ingestion.PdfReader", lambda path: reader)
    assert extract_pages(Path("guide.pdf"), [r"^CITY GUIDE$"]) == [
        (1, "First section"),
        (3, "Last section"),
    ]
    assert "Skipping page 2" in caplog.text
    assert "CITY GUIDE" in extract_pages(Path("guide.pdf"))[0][1]


def test_all_unreadable_pages_fail_clearly(monkeypatch):
    reader = SimpleNamespace(pages=[SimpleNamespace(extract_text=lambda: "")])
    monkeypatch.setattr("app.assistant.vector.ingestion.PdfReader", lambda path: reader)
    with pytest.raises(ValueError, match="no readable pages"):
        extract_pages(Path("scanned.pdf"))


def test_local_embeddings_use_the_correct_e5_prefixes():
    calls = []

    class Model:
        def embed(self, texts):
            calls.append(texts)
            return iter(np.array([[1.0, 0.0] for _ in texts]))

    embeddings = LocalEmbeddings(Model())
    assert embeddings.embed_documents(["A course rule"]) == [[1.0, 0.0]]
    assert embeddings.embed_query("My question") == [1.0, 0.0]
    assert calls == [["passage: A course rule"], ["query: My question"]]


def test_sections_do_not_mix_and_continuations_keep_their_heading():
    metadata = METADATA.model_copy(
        update={"section_pattern": r"^Section \d+: [^\n]+", "section_start_pattern": None}
    )
    pages = [
        (1, "Section 1: Eligibility\n" + "Eligibility rules. " * 100),
        (2, "Continuation of eligibility.\nSection 2: Payment\nPayment rules."),
    ]
    chunks = chunk_pages(pages, metadata)
    assert all(len(c.text) <= CHUNK_SIZE for c in chunks)
    assert all(not ("Section 1:" in c.text and "Section 2:" in c.text) for c in chunks)
    continuation = next(c for c in chunks if "Continuation" in c.text)
    assert continuation.page == 2 and continuation.text.startswith("Section 1: Eligibility")
    assert chunks[-1].text.startswith("Section 2: Payment")
    assert "section_pattern" not in chunks[-1].model_dump()


def test_section_context_is_not_carried_over_unreadable_pages():
    metadata = METADATA.model_copy(
        update={"section_pattern": r"^Section \d+: [^\n]+", "section_start_pattern": None}
    )
    chunks = chunk_pages([(1, "Section 1: Eligibility\nRules."), (3, "Unknown context.")], metadata)
    assert chunks[-1].text == "Unknown context."


def test_section_parsing_starts_only_after_the_configured_marker():
    metadata = METADATA.model_copy(
        update={"section_pattern": r"^Section \d+: [^\n]+", "section_start_pattern": r"^DETAILS$"}
    )
    chunks = chunk_pages(
        [
            (1, "Section 1: Overview\nTable content."),
            (2, "DETAILS\nPreface.\nSection 2: Payment\nRules."),
        ],
        metadata,
    )
    assert all(not c.text.startswith("Section 1:") for c in chunks if c.page == 2)
    assert chunks[-1].text.startswith("Section 2: Payment")


def test_heading_only_pages_keep_their_text():
    metadata = METADATA.model_copy(
        update={"section_pattern": r"^Section \d+: [^\n]+", "section_start_pattern": None}
    )
    chunks = chunk_pages([(1, "Section 1: Eligibility")], metadata)
    assert len(chunks) == 1 and chunks[0].text == "Section 1: Eligibility"


def test_exact_section_title_is_prioritized_over_an_incidental_mention(store):
    metadata = DocumentMetadata.model_validate(make_chunks()[0].model_dump())
    unrelated = chunk_pages([(1, "learning about application fees")], metadata)[0]
    unrelated.section_title = "Application Fees"
    relevant = chunk_pages([(2, "Financial aid eligibility rules")], metadata)[0]
    relevant.section_title = "Financial Aid"
    store.ingest([unrelated, relevant])
    results = store.search(
        "bylaw",
        "learning about financial aid",
        {"program": "ai", "curriculum_version": "2019"},
        limit=1,
    )
    assert results[0].section_title == "Financial Aid"
    assert results[0].score == pytest.approx(0)
    fallback = store.search(
        "bylaw", "learning", {"program": "ai", "curriculum_version": "2019"}, limit=1
    )
    assert fallback[0].section_title == "Application Fees"


@pytest.mark.parametrize(
    "model,dimension",
    [
        ("another-model", 384),
        ("intfloat/multilingual-e5-small", 768),
    ],
)
def test_unsupported_embedding_settings_fail_before_model_loading(monkeypatch, model, dimension):
    settings = Settings(_env_file=None, embedding_model=model, embedding_dim=dimension)
    monkeypatch.setattr("app.assistant.vector.service.get_settings", lambda: settings)
    get_embeddings.cache_clear()
    with pytest.raises(ValueError, match="EMBEDDING_DIM=384"):
        get_embeddings()


@pytest.mark.parametrize(
    "url,key",
    [
        ("http://localhost:6333", ""),
        ("https://vector.example.test", "test-api-key"),
    ],
)
def test_connection_accepts_optional_key_and_forwards_configured_key(monkeypatch, url, key):
    settings = Settings(_env_file=None, vector_db_url=url, vector_db_api_key=key)
    client = QdrantClient(":memory:")
    arguments = {}

    def connect(**kwargs):
        arguments.update(kwargs)
        return client

    monkeypatch.setattr("app.assistant.vector.service.get_settings", lambda: settings)
    monkeypatch.setattr("app.assistant.vector.service.get_embeddings", lambda: TestEmbeddings())
    monkeypatch.setattr("app.assistant.vector.service.QdrantClient", connect)
    store = VectorStore.from_settings()
    try:
        assert arguments["url"] == url
        assert arguments["api_key"] == (key or None)
    finally:
        store.client.close()


def test_connection_still_requires_a_url(monkeypatch):
    monkeypatch.setattr(
        "app.assistant.vector.service.get_settings", lambda: Settings(_env_file=None)
    )
    with pytest.raises(ValueError, match="VECTOR_DB_URL"):
        VectorStore.from_settings()
