"""Pydantic request and response models for the catalog."""

from pydantic import BaseModel


# One faculty in the catalog.
class Faculty(BaseModel):
    id: str
    name: str


# One major in a faculty, with the curriculum versions it has.
class Program(BaseModel):
    id: str
    name: str
    curriculum_versions: list[str]


# One course with its credit hours.
class Course(BaseModel):
    code: str
    title: str
    credits: int
