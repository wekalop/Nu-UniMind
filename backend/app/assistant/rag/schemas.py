"""Pydantic models for the RAG pipeline."""

from typing import Literal

from pydantic import BaseModel


# One condition as the LLM writes it. No defaults: the Gemini JSON schema does not take them.
class CardCheck(BaseModel):
    status: Literal["met", "pending", "missing"]
    text: str
    sources: list[int]


# What the LLM returns about a finished answer: the card for KAN-80 and follow-ups for KAN-81.
class AnswerCard(BaseModel):
    """`verdict` is "none" when the answer is not a yes / no / conditional decision."""

    verdict: Literal["yes", "no", "conditional", "none"]
    checks: list[CardCheck]
    next_step: str | None
    assumptions: str | None
    follow_ups: list[str]


# One earlier message of the conversation, so a follow-up question can refer back to it.
class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


# Who is asking, for Academic mode: the bylaw search scope, a line for the prompt, and
# whether the line includes the student's courses (only then can a check be met or missing).
# `record` is their GPA, credits, requirements and plan as text, when it could be worked out.
class StudentContext(BaseModel):
    scope: dict[str, str]
    description: str
    has_record: bool
    record: str | None = None
