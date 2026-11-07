"""Request and response models for the conversation history API."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

Mode = Literal["academic", "docs"]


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
