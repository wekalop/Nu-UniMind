"""Pydantic response models for conversation history."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.assistant.chat.schemas import Mode, Source

Role = Literal["user", "assistant"]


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


class ConversationRename(BaseModel):
    """New title for a conversation. Blank titles are rejected."""

    model_config = {"str_strip_whitespace": True}

    title: str = Field(
        min_length=1,
        max_length=200,
        examples=["Retake policy for failed courses"],
    )


class ConversationDetail(BaseModel):
    id: int
    title: str
    mode: Mode
    created_at: datetime
    updated_at: datetime
    messages: list[Message]
