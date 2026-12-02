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


class ProfileIn(BaseModel):
    """What the student fills in right after registering."""

    model_config = {"str_strip_whitespace": True}

    name: str = Field(min_length=2, max_length=150, examples=["Hassan Medhat"])
    student_no: str = Field(
        pattern=r"^\d{4,12}$",
        examples=["221002446"],
        description="The university ID number, digits only.",
    )


class Profile(BaseModel):
    """The signed-in student's profile. Name and ID stay empty until the student adds them."""

    email: str
    name: str | None = None
    student_no: str | None = None
