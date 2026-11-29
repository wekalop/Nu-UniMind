from functools import lru_cache

from langchain_core.embeddings import Embeddings
from qdrant_client import QdrantClient, models

from app.assistant.vector.schemas import (
    DocumentChunk,
    DocumentKind,
    SearchFilters,
    SearchResult,
)
from app.core.config import get_settings


@lru_cache(maxsize=1)
def get_embeddings() -> Embeddings:

    from langchain_huggingface import HuggingFaceEmbeddings

    return HuggingFaceEmbeddings(
        model_name=get_settings().embedding_model,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True, "prompt": "passage: "},
        query_encode_kwargs={"normalize_embeddings": True, "prompt": "query: "},
    )


class VectorStore:
    def __init__(
        self,
        client: QdrantClient,
        embeddings: Embeddings,
        collection: str,
        dimension: int = 384,
        embedding_model: str = "intfloat/multilingual-e5-small",
    ):
        self.client = client
        self.embeddings = embeddings
        self.collection = collection
        self.dimension = dimension
        self.embedding_model = embedding_model

    @classmethod
    def from_settings(cls) -> "VectorStore":
        settings = get_settings()
        if not settings.qdrant_url or not settings.qdrant_api_key.get_secret_value():
            raise ValueError("Fill QDRANT_URL and QDRANT_API_KEY in the root .env")
        client = QdrantClient(
            url=settings.qdrant_url,
            api_key=settings.qdrant_api_key.get_secret_value(),
            timeout=30,
        )
        return cls(
            client,
            get_embeddings(),
            settings.qdrant_collection,
            settings.embedding_dim,
            settings.embedding_model,
        )

    def prepare_collection(self) -> None:
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(
                self.collection,
                vectors_config=models.VectorParams(
                    size=self.dimension, distance=models.Distance.COSINE
                ),
            )
        config = self.client.get_collection(self.collection).config.params.vectors
        if not isinstance(config, models.VectorParams) or config.size != self.dimension:
            raise ValueError("Embedding dimension changed; use a new collection and re-ingest")
        if config.distance != models.Distance.COSINE:
            raise ValueError("This collection must use cosine similarity")
        for field in [
            "kind",
            "program",
            "curriculum_version",
            "document_id",
            "version",
            "embedding_model",
        ]:
            self.client.create_payload_index(
                self.collection, field, field_schema=models.PayloadSchemaType.KEYWORD, wait=True
            )

    def ingest(self, chunks: list[DocumentChunk]) -> int:
        if not chunks:
            raise ValueError("There are no chunks to ingest")
        self.prepare_collection()
        for start in range(0, len(chunks), 32):
            batch = chunks[start : start + 32]
            vectors = self.embeddings.embed_documents([chunk.text for chunk in batch])
            if len(vectors) != len(batch) or any(len(v) != self.dimension for v in vectors):
                raise ValueError("Embedding count or dimension does not match the collection")
            points = [
                models.PointStruct(
                    id=chunk.chunk_id,
                    vector=vector,
                    payload={
                        **chunk.model_dump(mode="json"),
                        "embedding_model": self.embedding_model,
                    },
                )
                for chunk, vector in zip(batch, vectors, strict=True)
            ]
            self.client.upsert(self.collection, points=points, wait=True)
        return len(chunks)

    def search(
        self,
        kind: DocumentKind,
        query: str,
        filters: SearchFilters | dict | None = None,
        *,
        limit: int = 3,
        min_score: float | None = None,
    ) -> list[SearchResult]:
        if kind not in ("bylaw", "procedure"):
            raise ValueError("kind must be bylaw or procedure")
        if not query.strip() or not 1 <= limit <= 20:
            raise ValueError("Provide a nonempty query and a limit between 1 and 20")
        scope = SearchFilters.model_validate(filters or {})
        if kind == "bylaw" and (not scope.program or not scope.curriculum_version):
            raise ValueError("Bylaw search requires program and curriculum_version")
        conditions = {
            "kind": kind,
            "embedding_model": self.embedding_model,
            **scope.model_dump(exclude_none=True),
        }
        result = self.client.query_points(
            collection_name=self.collection,
            query=self.embeddings.embed_query(query),
            query_filter=models.Filter(
                must=[
                    models.FieldCondition(key=key, match=models.MatchValue(value=value))
                    for key, value in conditions.items()
                ]
            ),
            limit=limit,
            score_threshold=min_score,
            with_payload=True,
        )
        return [SearchResult(**point.payload, score=point.score) for point in result.points]
