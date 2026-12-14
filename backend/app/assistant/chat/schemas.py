"""Pydantic request and response models for chat."""

from typing import Literal

from pydantic import BaseModel, Field

Mode = Literal["academic", "docs"]


# A question for one assistant; `stream` asks for server-sent events. Send
# `conversation_id` to continue a saved chat; omit it to start a new one.
class ChatRequest(BaseModel):
    mode: Mode
    question: str = Field(min_length=1)
    stream: bool = False
    conversation_id: int | None = Field(default=None, ge=1)


# A passage an answer cites.
class Source(BaseModel):
    """A document passage an answer is based on. Same shape as in conversation history."""

    title: str
    page: int = Field(ge=1)
    version: str
    excerpt: str | None = None
    document_id: str | None = None


# One condition behind an Academic answer, with the numbers of the sources it rests on.
class Check(BaseModel):
    """`met` and `missing` only when the student's record shows it; otherwise `pending`."""

    status: Literal["met", "pending", "missing"]
    text: str
    sources: list[int] = []


# The answer as a card: the verdict, the conditions behind it, the next step and assumptions.
class StructuredAnswer(BaseModel):
    """Restates the answer text; it adds no facts. Source numbers match `sources`."""

    verdict: Literal["yes", "no", "conditional", "not_found"]
    checks: list[Check] = []
    next_step: str | None = None
    assumptions: str | None = None


# A button under the answer: a follow-up question to send, or a page to open.
class Suggestion(BaseModel):
    """`question` is set for kind `question`; `target` (an app path) for kind `action`."""

    kind: Literal["question", "action"]
    label: str
    question: str | None = None
    target: str | None = None


# The answer text, its sources, and the optional card and follow-up buttons.
class ChatResponse(BaseModel):
    """`structured` is null for Docs answers, greetings and answers that are not a decision.

    `conversation_id` and `conversation_title` identify the saved chat; they are null only
    for the mock examples in the OpenAPI docs.
    """

    answer: str
    sources: list[Source]
    structured: StructuredAnswer | None = None
    suggestions: list[Suggestion] = []
    conversation_id: int | None = None
    conversation_title: str | None = None
