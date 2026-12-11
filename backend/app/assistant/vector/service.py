"""Vector DB access, local embeddings, document ingestion and retrieval."""

import re
from functools import lru_cache
from math import isfinite
from typing import get_args

from langchain_core.embeddings import Embeddings
from qdrant_client import QdrantClient, models

from app.assistant.vector.schemas import (
    DocumentChunk,
    DocumentKind,
    SearchFilters,
    SearchResult,
)
from app.core.config import get_settings


class LocalEmbeddings(Embeddings):
    def __init__(self, model):
        self.model = model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self.model.embed(["passage: " + t for t in texts])]

    def embed_query(self, text: str) -> list[float]:
        return next(iter(self.model.embed(["query: " + text]))).tolist()


@lru_cache(maxsize=1)
def get_embeddings() -> Embeddings:
    settings = get_settings()
    if (
        settings.embedding_model != "intfloat/multilingual-e5-small"
        or settings.embedding_dim != 384
    ):
        raise ValueError(
            "Phase 1 requires EMBEDDING_MODEL=intfloat/multilingual-e5-small and EMBEDDING_DIM=384"
        )

    from fastembed import TextEmbedding
    from fastembed.common.model_description import ModelSource, PoolingType

    name = settings.embedding_model
    if not any(model["model"] == name for model in TextEmbedding.list_supported_models()):
        TextEmbedding.add_custom_model(
            model=name,
            pooling=PoolingType.MEAN,
            normalization=True,
            sources=ModelSource(hf=name),
            dim=384,
            model_file="onnx/model.onnx",
        )
    return LocalEmbeddings(TextEmbedding(model_name=name, threads=2))


class VectorStore:
    def __init__(
        self,
        client: QdrantClient,
        embeddings: Embeddings,
        collection: str,
        dimension: int = 384,
        embedding_model: str = "intfloat/multilingual-e5-small:onnx",
    ):
        self.client = client
        self.embeddings = embeddings
        self.collection = collection
        self.dimension = dimension
        self.embedding_model = embedding_model

    @classmethod
    def from_settings(cls) -> "VectorStore":
        settings = get_settings()
        if not settings.vector_db_url:
            raise ValueError("Fill VECTOR_DB_URL in the root .env")
        embeddings = get_embeddings()
        client = QdrantClient(
            url=settings.vector_db_url,
            api_key=settings.vector_db_api_key.get_secret_value() or None,
            timeout=30,
        )
        return cls(
            client,
            embeddings,
            settings.vector_db_collection,
            settings.embedding_dim,
            settings.embedding_model + ":onnx",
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
        scope = {(chunk.document_id, chunk.version) for chunk in chunks}
        if len(scope) != 1:
            raise ValueError("Ingest one document and version at a time")
        self.prepare_collection()
        points = []
        for start in range(0, len(chunks), 32):
            batch = chunks[start : start + 32]
            vectors = self.embeddings.embed_documents([chunk.text for chunk in batch])
            if len(vectors) != len(batch) or any(
                len(v) != self.dimension or not all(isfinite(value) for value in v) for v in vectors
            ):
                raise ValueError("Embedding count or dimension does not match the collection")
            points.extend(
                models.PointStruct(
                    id=chunk.chunk_id,
                    vector=vector,
                    payload={
                        **chunk.model_dump(mode="json"),
                        "embedding_model": self.embedding_model,
                    },
                )
                for chunk, vector in zip(batch, vectors, strict=True)
            )
        self.client.upsert(self.collection, points=points, wait=True)
        document_id, version = next(iter(scope))
        self.client.delete(
            self.collection,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="document_id", match=models.MatchValue(value=document_id)
                        ),
                        models.FieldCondition(
                            key="version", match=models.MatchValue(value=version)
                        ),
                    ],
                    must_not=[models.HasIdCondition(has_id=[point.id for point in points])],
                )
            ),
            wait=True,
        )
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
        if kind not in get_args(DocumentKind):
            raise ValueError("kind must be bylaw, procedure, or program_specification")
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
            limit=max(limit * 3, 10),
            score_threshold=min_score,
            with_payload=True,
        )
        results = [SearchResult(**point.payload, score=point.score) for point in result.points]
        query_words = " " + " ".join(re.findall(r"\w+", query.casefold())) + " "

        def rank(result: SearchResult) -> tuple[bool, float]:
            title = " ".join(re.findall(r"\w+", (result.section_title or "").casefold()))
            title_match = bool(title and " " + title + " " in query_words)
            return title_match, result.score

        return sorted(results, key=rank, reverse=True)[:limit]
