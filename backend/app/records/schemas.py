"""Pydantic request and response models for the student record."""

from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

Grade = Literal["A+", "A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D+", "D", "F", "P"]


# One course on the record.
class RecordCourse(BaseModel):
    """One course the student took or is taking. A completed course needs its grade."""

    code: str = Field(max_length=30, examples=["CSAI 201"])
    term: str = Field(pattern=r"^(Fall|Spring|Summer) \d{4}$", examples=["Fall 2025"])
    status: Literal["completed", "in_progress", "withdrawn"]
    grade: Grade | None = Field(default=None, examples=["B+"])

    # A grade only makes sense for a finished course, and a finished course must have one.
    @model_validator(mode="after")
    def grade_matches_status(self) -> Self:
        if (self.status == "completed") != (self.grade is not None):
            raise ValueError("a completed course needs a grade; other courses take none")
        return self


# The record sent from onboarding.
class StudentRecordIn(BaseModel):
    """The record from onboarding. `sample` marks a sample record instead of the student's own."""

    faculty_id: int
    program_id: int
    curriculum_version: str = Field(max_length=20, examples=["2019"])
    source: Literal["self", "sample"] = "self"
    courses: list[RecordCourse] = Field(max_length=200)


# The record as saved.
class StudentRecord(StudentRecordIn):
    """The record as saved."""


# What the student fills in right after registering.
class ProfileIn(BaseModel):
    """What the student fills in right after registering."""

    model_config = {"str_strip_whitespace": True}

    name: str = Field(min_length=2, max_length=150, examples=["Hassan Medhat"])
    student_no: str = Field(
        pattern=r"^\d{4,12}$",
        examples=["221002446"],
        description="The university ID number, digits only.",
    )


# The signed-in student's profile and which record the Academic Assistant uses.
class Profile(BaseModel):
    """Name and ID stay empty until the student adds them. `program`, `curriculum_version`
    and `record_source` stay empty until onboarding saves a record."""

    email: str
    name: str | None = None
    student_no: str | None = None
    program: str | None = Field(default=None, examples=["BSc Artificial Intelligence"])
    curriculum_version: str | None = Field(default=None, examples=["2019"])
    record_source: Literal["self", "sample"] | None = None
    transcript_reminder_term: str | None = None


class Lecture(BaseModel):
    code: str = Field(min_length=1, max_length=30)
    title: str = Field(max_length=300)
    confirmed_code: str | None = Field(default=None, max_length=30)
    credits: float = Field(ge=0, allow_inf_nan=False)
    grade: Grade | Literal["W", "I", "IP"] | None = None


class Transcript(BaseModel):
    term: str = Field(pattern=r"^(Fall|Spring|Summer) [0-9]{4}$")
    attempted_credits: float = Field(ge=0, allow_inf_nan=False)
    earned_credits: float = Field(ge=0, allow_inf_nan=False)
    term_gpa: float = Field(ge=0, allow_inf_nan=False)
    overall_gpa: float = Field(ge=0, allow_inf_nan=False)
    courses: list[Lecture] = Field(min_length=1)


class CourseSuggestion(BaseModel):
    code: str
    title: str


class TranscriptPreview(Transcript):
    curriculum_id: int
    curriculum_version: str
    unmatched_codes: list[str]
    suggestions: dict[str, list[CourseSuggestion]]
