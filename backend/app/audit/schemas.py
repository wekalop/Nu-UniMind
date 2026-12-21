"""Pydantic response models for the graduation audit."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

# complete: the credits are earned. in_progress: started, not finished. remaining: not started.
# unresolved: courses the catalog does not place in any requirement group.
AuditStatus = Literal["complete", "in_progress", "remaining", "unresolved"]
CourseState = Literal["passed", "in_progress", "failed", "not_taken"]


# Where a result comes from: the bylaw the student's curriculum follows.
class AuditSource(BaseModel):
    """The bylaw of the student's curriculum and the part of it a result applies."""

    document: str = Field(examples=["BSc Artificial Intelligence bylaws"])
    version: str = Field(examples=["2019"])
    effective_from: date
    section: str = Field(examples=["Requirement groups"])


# One course of a requirement group and where the student stands with it.
class AuditCourse(BaseModel):
    """`grade` and `term` come from the attempt that counts: the latest one. `elective` names the
    elective choice the course fills (or could fill). `counted` is false for an elective taken
    beyond what its choice needs: it still counts in the GPA, but not toward the credits."""

    code: str = Field(examples=["CSCI 101"])
    title: str
    credits: int
    state: CourseState
    grade: str | None = None
    term: str | None = None
    elective: str | None = Field(default=None, examples=["Humanities"])
    counted: bool = True


# One elective choice inside a requirement group, for example "4 credits of Humanities".
class ElectiveAudit(BaseModel):
    """Counted in courses when `required_courses` is set ("choose 3"), otherwise in credits.
    `compulsory` lists the courses the choice also needs, such as a track's required courses."""

    name: str
    status: AuditStatus
    track: str | None = None
    required_credits: int
    required_courses: int | None = None
    earned_credits: int
    in_progress_credits: int
    earned_courses: int
    compulsory: list[str] = []
    source: AuditSource


# One requirement group, for example Program Core Requirements.
class RequirementAudit(BaseModel):
    """Credits earned and in progress against the group's minimum."""

    name: str
    status: AuditStatus
    required_credits: int
    earned_credits: int
    in_progress_credits: int
    courses: list[AuditCourse]
    electives: list[ElectiveAudit] = []
    source: AuditSource


# The degree's total credits.
class CreditsAudit(BaseModel):
    """Counted credits against the program total: an extra elective adds nothing."""

    status: AuditStatus
    required_credits: int
    earned_credits: int
    in_progress_credits: int
    source: AuditSource


# The cumulative GPA and the graduation minimum.
class GpaAudit(BaseModel):
    """`gpa` is empty until the record has a course with a letter grade."""

    gpa: float | None = Field(examples=[3.12])
    graded_credits: int
    minimum: float = 2.0
    meets_minimum: bool | None
    source: AuditSource


# The whole audit for the signed-in student.
class GraduationAudit(BaseModel):
    """Computed from the saved record; nothing here is stored."""

    program: str
    curriculum_version: str
    record_source: Literal["self", "sample"] | None
    requirements: list[RequirementAudit]
    credits: CreditsAudit
    gpa: GpaAudit
