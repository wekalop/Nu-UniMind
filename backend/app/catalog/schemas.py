"""Pydantic request and response models for the catalog."""

from pydantic import BaseModel


# A faculty, for example Information Technology and Computer Science.
class Faculty(BaseModel):
    id: int
    name: str


# A major and the curriculum versions a student can follow.
class Program(BaseModel):
    """A major and the curriculum versions a student can follow."""

    id: int
    name: str
    total_credits: int
    curriculum_versions: list[str]


# A course of one curriculum, with the requirement group it counts toward.
class Course(BaseModel):
    """A course of one curriculum, with the requirement group it counts toward."""

    code: str
    title: str
    credits: int
    requirement: str | None = None
    prerequisites: list[str] = []


class OnboardingCurriculum(BaseModel):
    version: str
    courses: list[Course]
