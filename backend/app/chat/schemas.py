"""Pydantic request and response models for chat."""

from typing import Literal

from pydantic import BaseModel, Field

Mode = Literal["academic", "docs"]


class ChatRequest(BaseModel):
    mode: Mode
    question: str = Field(min_length=1)


class Source(BaseModel):
    title: str
    page: int
    version: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
