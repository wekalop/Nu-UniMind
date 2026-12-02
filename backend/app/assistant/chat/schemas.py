"""Pydantic request and response models for chat."""

from typing import Literal

from pydantic import BaseModel, Field

Mode = Literal["academic", "docs"]


class ChatRequest(BaseModel):
    mode: Mode
    question: str = Field(min_length=1)
    stream: bool = False


class Source(BaseModel):
    """A document passage an answer is based on. Same shape as in conversation history."""

    title: str
    page: int = Field(ge=1)
    version: str
    excerpt: str | None = None
    document_id: str | None = None


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
