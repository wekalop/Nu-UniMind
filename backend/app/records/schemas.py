"""Pydantic request and response models for the student record."""

from typing import Literal

from pydantic import BaseModel, Field


class RecordCourse(BaseModel):
    code: str
    term: str = Field(examples=["Fall 2025"])
    status: Literal["passed", "failed", "in_progress"]
    grade: str | None = Field(default=None, examples=["B+"])


class StudentRecordIn(BaseModel):
    faculty_id: str
    program_id: str
    curriculum_version: str
    courses: list[RecordCourse]


class StudentRecord(StudentRecordIn):
    source: Literal["self", "sample"]
