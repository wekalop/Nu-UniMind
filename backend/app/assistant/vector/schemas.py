from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

DocumentKind = Literal["bylaw", "procedure"]


class DocumentMetadata(BaseModel):
    document_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    kind: DocumentKind
    program: str | None = None
    curriculum_version: str | None = None
    version: str = Field(min_length=1)
    effective_date: date | None = None
    source_file: str = Field(min_length=1)

    @model_validator(mode="after")
    def require_bylaw_scope(self) -> "DocumentMetadata":
        if self.kind == "bylaw" and (not self.program or not self.curriculum_version):
            raise ValueError("Bylaws require a program and curriculum_version")
        return self


class DocumentChunk(DocumentMetadata):
    chunk_id: str
    page: int = Field(ge=1)
    text: str = Field(min_length=1)


class SearchFilters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    program: str | None = None
    curriculum_version: str | None = None
    document_id: str | None = None
    version: str | None = None


class SearchResult(DocumentChunk):
    score: float
