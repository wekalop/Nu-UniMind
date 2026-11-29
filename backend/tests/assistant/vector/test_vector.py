from pathlib import Path

import pytest
from langchain_core.embeddings import Embeddings
from qdrant_client import QdrantClient

from app.assistant.vector.ingestion import CHUNK_SIZE, chunk_pages, extract_pages
from app.assistant.vector.schemas import DocumentMetadata, SearchFilters
from app.assistant.vector.service import VectorStore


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
    pages = extract_pages(SOURCE)
    assert len(pages) == 50

    assert "136" in dict(pages)[11]
    assert "613" not in dict(pages)[11]
    metadata = DocumentMetadata(
        document_id="ai",
        title="AI bylaws",
        kind="bylaw",
        program="bsc-ai",
        curriculum_version="2019",
        version="2019",
        source_file=SOURCE.name,
    )
    chunks = chunk_pages(pages, metadata)
    assert {chunk.page for chunk in chunks} == set(range(1, 51))
    assert all(0 < len(chunk.text) <= CHUNK_SIZE for chunk in chunks)
    assert [c.chunk_id for c in chunks] == [c.chunk_id for c in chunk_pages(pages, metadata)]
