"""Study plan and what-if planner.

Plain Python, no FastAPI imports, callable from tests and other modules.

The plan takes what the graduation audit says is still missing and lays it out term by term:
a course goes after the courses it needs, and a term holds at most the credits the bylaws allow
(AI 2019, Article 16): 18 in Fall or Spring, 13 while the GPA is below 2.00, and 6 in a summer.
A what-if change runs the same on a changed copy of the record; nothing is saved.
"""

import re
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.schemas import AuditCourse, GraduationAudit
from app.audit.service import _term_key, audit_inputs, build_audit
from app.core.errors import AppError
from app.db.models import Course, CoursePrerequisite, Student
from app.planner.schemas import PlanCourse, PlanTerm, StudyPlan, WhatIfChange, WhatIfResult

MAIN_MAX_CREDITS = 18
LOW_GPA_MAX_CREDITS = 13
SUMMER_MAX_CREDITS = 6
LOW_GPA = 2.0
MAX_TERMS = 24
_SEASONS = ["Spring", "Summer", "Fall"]
ASSUMPTIONS = [
    "Courses in progress are passed this term.",
    "Electives are examples: any course of the same elective choice works.",
    "No summer terms unless you add one.",
]


# The term after this one: Spring, then Summer, then Fall, then the next Spring.
def _next_term(term: str) -> str:
    season, year = term.split()
    index = _SEASONS.index(season)
    return f"{_SEASONS[(index + 1) % 3]} {int(year) + (index == 2)}"


# The term a date falls in: Spring until May, Summer until August, then Fall.
def _term_of(day: date) -> str:
    season = "Spring" if day.month <= 5 else "Summer" if day.month <= 8 else "Fall"
    return f"{season} {day.year}"


# Sort order for planning: lower-level courses first ("CSCI 101" before "AIS 301").
def _level(course: PlanCourse) -> tuple[int, str]:
    number = re.search(r"\d+", course.code or "")
    return (int(number[0]) // 100 if number else 9), course.code or ""


# A course of the audit as it goes into the plan.
def _plan_course(course: AuditCourse, requirement: str) -> PlanCourse:
    return PlanCourse(
        code=course.code,
        title=course.title,
        credits=course.credits,
        requirement=requirement,
        elective=course.elective,
    )


# What the audit says is still missing: each group's compulsory courses not passed, then enough
# eligible electives for each choice (ones whose prerequisites the plan can meet), then a block
# of credits for anything the catalog lists no course for.
def _needed(audit: GraduationAudit, prerequisites: dict[str, list[str]]) -> list[PlanCourse]:
    done = {
        c.code
        for g in audit.requirements
        for c in g.courses
        if c.state in ("passed", "in_progress")
    }
    needed: list[PlanCourse] = []
    for group in audit.requirements:
        if group.status == "unresolved":
            continue
        compulsory = {code for choice in group.electives for code in choice.compulsory}
        open_courses = [c for c in group.courses if c.state in ("not_taken", "failed")]
        planned = [
            _plan_course(c, group.name)
            for c in open_courses
            if c.elective is None or c.code in compulsory
        ]
        reachable = done | {c.code for c in planned}

        for choice in group.electives:
            taken = [
                c
                for c in group.courses
                if c.elective == choice.name and c.counted and c.state in ("passed", "in_progress")
            ]
            credits, count = sum(c.credits for c in taken), len(taken)
            for course in open_courses:
                if choice.required_courses is not None:
                    full = count >= choice.required_courses
                else:
                    full = credits >= choice.required_credits
                if full:
                    break
                if course.elective != choice.name or course.code in compulsory:
                    continue
                if all(p in reachable for p in prerequisites.get(course.code, [])):
                    planned.append(_plan_course(course, group.name))
                    credits, count = credits + course.credits, count + 1
            if choice.required_courses is None and credits < choice.required_credits:
                planned.append(
                    PlanCourse(
                        code=None,
                        title=f"{choice.name} elective",
                        credits=choice.required_credits - credits,
                        requirement=group.name,
                        elective=choice.name,
                    )
                )

        gap = (
            group.required_credits
            - group.earned_credits
            - group.in_progress_credits
            - sum(c.credits for c in planned)
        )
        if gap > 0:
            planned.append(
                PlanCourse(
                    code=None, title=f"{group.name} credits", credits=gap, requirement=group.name
                )
            )
        needed += planned
    return needed


# How many planned courses still wait on each course, along the longest chain: AIS 463 needs
# CSCI 461, so CSCI 461 heads a chain of 2. Longer chains go first so they finish in time.
def _chains(courses: list[PlanCourse], prerequisites: dict[str, list[str]]) -> dict[str, int]:
    codes = {c.code for c in courses if c.code}
    unlocks: dict[str, list[str]] = {}
    for code in codes:
        for prerequisite in prerequisites.get(code, []):
            unlocks.setdefault(prerequisite, []).append(code)
    lengths: dict[str, int] = {}

    # The chain length below one course, computed once each.
    def length(code: str) -> int:
        if code not in lengths:
            lengths[code] = 0
            lengths[code] = 1 + max((length(c) for c in unlocks.get(code, [])), default=0)
        return lengths[code]

    return {code: length(code) for code in codes}


# Lay the courses out from `start`: each term takes, longest chain first, the courses whose
# prerequisites are finished in an earlier term, up to the term's credit limit. Summers are used
# only when listed. `not_before` keeps a postponed course out until after the term it names.
def _schedule(
    courses: list[PlanCourse],
    prerequisites: dict[str, list[str]],
    done: set[str],
    start: str,
    max_credits: int,
    summers: set[str],
    not_before: dict[str, str],
) -> tuple[list[PlanTerm], list[PlanCourse]]:
    chains = _chains(courses, prerequisites)
    left = sorted(courses, key=lambda c: (-chains.get(c.code or "", 0), _level(c)))
    finished = set(done)
    terms: list[PlanTerm] = []
    term = start

    # Whether a postponed course must still wait in this term.
    def waiting(course: PlanCourse) -> bool:
        limit = not_before.get(course.code or "")
        return limit is not None and _term_key(term) <= _term_key(limit)

    for _ in range(MAX_TERMS):
        if not left:
            break
        summer = term.startswith("Summer")
        if summer and term not in summers:
            term = _next_term(term)
            continue
        cap = SUMMER_MAX_CREDITS if summer else max_credits
        placed: list[PlanCourse] = []
        for course in left:
            if waiting(course):
                continue
            if any(p not in finished for p in prerequisites.get(course.code or "", [])):
                continue
            if sum(c.credits for c in placed) + course.credits <= cap:
                placed.append(course)
        if placed:
            terms.append(
                PlanTerm(
                    term=term,
                    status="planned",
                    credits=sum(c.credits for c in placed),
                    courses=placed,
                )
            )
            finished |= {c.code for c in placed if c.code}
            left = [c for c in left if all(c is not p for p in placed)]
        elif not summer and not any(waiting(c) for c in left):
            break
        term = _next_term(term)
    return terms, left


# The plan for one version of the record: the terms in progress now, then the planned terms.
def build_plan(
    inputs: dict[str, Any],
    prerequisites: dict[str, list[str]],
    today: date,
    *,
    dropped: frozenset[str] = frozenset(),
    summers: frozenset[str] = frozenset(),
    not_before: dict[str, str] | None = None,
) -> StudyPlan:
    attempts = [
        a for a in inputs["attempts"] if not (a.status == "in_progress" and a.code in dropped)
    ]
    audit = build_audit(**{**inputs, "attempts": attempts})
    max_credits = MAIN_MAX_CREDITS
    if audit.gpa.gpa is not None and audit.gpa.gpa < LOW_GPA:
        max_credits = LOW_GPA_MAX_CREDITS

    current: dict[str, list[PlanCourse]] = {}
    for group in audit.requirements:
        for course in group.courses:
            if course.state == "in_progress":
                current.setdefault(course.term or "", []).append(_plan_course(course, group.name))
    terms = [
        PlanTerm(term=t, status="current", credits=sum(c.credits for c in cs), courses=cs)
        for t, cs in sorted(current.items(), key=lambda item: _term_key(item[0]))
    ]

    recorded = sorted({a.term for a in attempts}, key=_term_key)
    start = _next_term(_term_of(today))
    if recorded and _term_key(_next_term(recorded[-1])) > _term_key(start):
        start = _next_term(recorded[-1])
    planned, unscheduled = _schedule(
        _needed(audit, prerequisites),
        prerequisites,
        {
            c.code
            for g in audit.requirements
            for c in g.courses
            if c.state in ("passed", "in_progress")
        },
        start,
        max_credits,
        set(summers),
        not_before or {},
    )
    terms += planned

    graduation = None
    if not unscheduled:
        graduation = terms[-1].term if terms else (recorded[-1] if recorded else None)
    return StudyPlan(
        terms=terms,
        graduation_term=graduation,
        unscheduled=unscheduled,
        max_credits=max_credits,
        summer_max_credits=SUMMER_MAX_CREDITS,
        assumptions=ASSUMPTIONS,
        source=inputs["source"].model_copy(update={"section": "Registration load per term"}),
    )


# Apply the changes to a copy of the plan: postpone a planned course one term, drop (or
# postpone) a course in progress, or add a summer term. Unknown courses are refused.
def what_if(
    inputs: dict[str, Any],
    prerequisites: dict[str, list[str]],
    today: date,
    changes: list[WhatIfChange],
) -> WhatIfResult:
    baseline = build_plan(inputs, prerequisites, today)
    in_progress = {c.code for t in baseline.terms if t.status == "current" for c in t.courses}
    planned_in = {
        c.code: t.term for t in baseline.terms if t.status == "planned" for c in t.courses if c.code
    }
    dropped: set[str] = set()
    summers: set[str] = set()
    not_before: dict[str, str] = {}
    for change in changes:
        if change.kind == "add_summer":
            summers.add(change.term or "")
        elif change.code in in_progress:
            dropped.add(change.code)
        elif change.kind == "postpone" and change.code in planned_in:
            not_before[change.code] = planned_in[change.code]
        else:
            message = (
                f"{change.code} is not a course you are taking now."
                if change.kind == "drop"
                else f"{change.code} is not in your plan."
            )
            raise AppError(message, code="not_in_plan", status_code=422)

    scenario = build_plan(
        inputs,
        prerequisites,
        today,
        dropped=frozenset(dropped),
        summers=frozenset(summers),
        not_before=not_before,
    )
    change = None
    if baseline.graduation_term and scenario.graduation_term:
        before = _term_key(baseline.graduation_term)
        after = _term_key(scenario.graduation_term)
        change = "earlier" if after < before else "later" if after > before else "same"
    return WhatIfResult(baseline=baseline, scenario=scenario, graduation_change=change)


# The prerequisites of the student's curriculum: course code to the codes it needs.
def _prerequisites(db: Session, student_id: str) -> dict[str, list[str]]:
    student = db.get(Student, int(student_id))
    needs = Course.__table__.alias("needs")
    rows = db.execute(
        select(Course.code, needs.c.code)
        .join(CoursePrerequisite, CoursePrerequisite.course_id == Course.id)
        .join(needs, needs.c.id == CoursePrerequisite.prerequisite_id)
        .where(CoursePrerequisite.curriculum_id == student.curriculum_id)
    )
    prerequisites: dict[str, list[str]] = {}
    for code, prerequisite in rows:
        prerequisites.setdefault(code, []).append(prerequisite)
    return prerequisites


# GET /me/plan: the signed-in student's remaining courses, term by term.
def get_plan(db: Session, student_id: str, today: date | None = None) -> StudyPlan:
    inputs = audit_inputs(db, student_id)
    return build_plan(inputs, _prerequisites(db, student_id), today or date.today())


# POST /me/plan/what-if: the plan with the changes applied, next to the plan without them.
def get_what_if(
    db: Session, student_id: str, changes: list[WhatIfChange], today: date | None = None
) -> WhatIfResult:
    inputs = audit_inputs(db, student_id)
    return what_if(inputs, _prerequisites(db, student_id), today or date.today(), changes)
