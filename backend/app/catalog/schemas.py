"""Pydantic request and response models for the catalog."""

from pydantic import BaseModel


class Faculty(BaseModel):
    id: str
    name: str


class Program(BaseModel):
    id: str
    name: str
    curriculum_versions: list[str]


class Course(BaseModel):
    code: str
    title: str
    credits: int
