"""Request and response models for the conversation history API."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Mode = Literal["academic", "docs"]
Role = Literal["user", "assistant"]


class Source(BaseModel):
    """A document passage an assistant answer was based on."""

    title: str = Field(examples=["Academic Bylaws, Article 14: Prerequisites and credit load"])
    page: int = Field(ge=1, examples=[12])
    version: str = Field(examples=["2023"])
    excerpt: str | None = None
    document_id: str | None = None


class Message(BaseModel):
    id: int
    role: Role
    content: str
    sources: list[Source] = Field(default_factory=list)
    created_at: datetime


class ConversationSummary(BaseModel):
    """One row in the history sidebar."""

    id: int
    title: str
    mode: Mode
    created_at: datetime
    updated_at: datetime
    message_count: int


class ConversationList(BaseModel):
    conversations: list[ConversationSummary]
    total: int


class ConversationDetail(BaseModel):
    id: int
    title: str
    mode: Mode
    created_at: datetime
    updated_at: datetime
    messages: list[Message]
