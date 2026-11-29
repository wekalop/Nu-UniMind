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


class ConversationDetail(BaseModel):
    id: int
    title: str
    mode: Mode
    created_at: datetime
    updated_at: datetime
    messages: list[Message]
