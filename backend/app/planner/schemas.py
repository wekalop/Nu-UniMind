"""Pydantic request and response models for the study plan and what-if planner."""

from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

from app.audit.schemas import AuditSource

TERM_PATTERN = r"^(Fall|Spring|Summer) \d{4}$"


# One course in a term of the plan.
class PlanCourse(BaseModel):
    """`code` is empty for a block of credits the catalog lists no course for. An elective is an
    example: any course of the same `elective` choice works."""

    code: str | None = Field(examples=["AIS 301"])
    title: str
    credits: int
    requirement: str | None = None
    elective: str | None = None


# One term: the courses in progress now, or the courses planned for it.
class PlanTerm(BaseModel):
    term: str = Field(examples=["Spring 2027"])
    status: Literal["current", "planned"]
    credits: int
    courses: list[PlanCourse]


# The remaining courses laid out term by term until graduation.
class StudyPlan(BaseModel):
    """`graduation_term` is empty when some course cannot be placed (`unscheduled`), for example
    because a prerequisite is missing from the plan."""

    terms: list[PlanTerm]
    graduation_term: str | None = Field(examples=["Spring 2028"])
    unscheduled: list[PlanCourse] = []
    max_credits: int = Field(description="Most credits planned in a Fall or Spring term.")
    summer_max_credits: int
    assumptions: list[str]
    source: AuditSource


# One change to try: postpone a course one term, drop a course in progress, or add a summer.
class WhatIfChange(BaseModel):
    """`code` is needed for postpone and drop; `term` (a summer, like "Summer 2027") for
    add_summer."""

    kind: Literal["postpone", "drop", "add_summer"]
    code: str | None = Field(default=None, max_length=30, examples=["AIS 301"])
    term: str | None = Field(default=None, pattern=TERM_PATTERN, examples=["Summer 2027"])

    # Each kind needs its own field.
    @model_validator(mode="after")
    def fields_match_kind(self) -> Self:
        if self.kind == "add_summer" and not (self.term or "").startswith("Summer"):
            raise ValueError("add_summer needs a summer term, like Summer 2027")
        if self.kind in ("postpone", "drop") and not self.code:
            raise ValueError(f"{self.kind} needs a course code")
        return self


# The changes to try together.
class WhatIfRequest(BaseModel):
    changes: list[WhatIfChange] = Field(min_length=1, max_length=10)


# The plan before and after the changes. Nothing is saved.
class WhatIfResult(BaseModel):
    """`graduation_change` compares the two graduation terms; empty when either is unknown."""

    baseline: StudyPlan
    scenario: StudyPlan
    graduation_change: Literal["earlier", "same", "later"] | None
