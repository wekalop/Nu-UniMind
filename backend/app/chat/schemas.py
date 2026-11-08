"""Pydantic request and response models for chat."""

from typing import Literal

from pydantic import BaseModel, Field

Mode = Literal["academic", "docs"]


# Body of POST /chat: which assistant and the question.
class ChatRequest(BaseModel):
    mode: Mode
    question: str = Field(min_length=1)


# A document passage an answer is based on (same shape as in conversation history).
class Source(BaseModel):
    """A document passage an answer is based on. Same shape as in conversation history."""

    title: str
    page: int = Field(ge=1)
    version: str
    excerpt: str | None = None
    document_id: str | None = None


# The answer and the sources it came from.
class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
