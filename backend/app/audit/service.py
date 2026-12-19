"""Graduation audit logic.

Plain Python, no FastAPI imports, callable from tests and other modules (the Home dashboard and
the what-if planner reuse `build_audit`).

Rules from the bylaws (AI 2019, Articles 21 to 23):
- Grade points per credit hour: A 4.00 down to F 0.00. D is the lowest pass.
- An F counts in the GPA but earns no credits. When a course is repeated, only the latest attempt
  counts.
- P (pass) and W (withdrawn) are left out of the GPA.
- Graduation needs a cumulative GPA of at least 2.00.
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.schemas import (
    AuditCourse,
    AuditSource,
    AuditStatus,
    CreditsAudit,
    GpaAudit,
    GraduationAudit,
    RequirementAudit,
)
from app.core.errors import NotFoundError, UnauthorizedError
from app.db.models import Course, CurriculumCourse, Enrollment, Requirement, Student

GRADE_POINTS = {
    "A+": 4.0,
    "A": 4.0,
    "A-": 3.7,
    "B+": 3.3,
    "B": 3.0,
    "B-": 2.7,
    "C+": 2.3,
    "C": 2.0,
    "C-": 1.7,
    "D+": 1.3,
    "D": 1.0,
    "F": 0.0,
}
GPA_MINIMUM = 2.0
UNASSIGNED = "Not assigned to a requirement group"
_SEASONS = {"Spring": 0, "Summer": 1, "Fall": 2}


# One course of the curriculum, as the audit needs it.
@dataclass
class CatalogCourse:
    code: str
    title: str
    credits: int
    requirement: str | None


# One attempt of a course on the student's record.
@dataclass
class Attempt:
    code: str
    term: str
    status: str
    grade: str | None


# Sorts terms in time order: "Fall 2024" comes after "Summer 2024".
def _term_key(term: str) -> tuple[int, int]:
    season, year = term.split()
    return int(year), _SEASONS[season]


# The latest completed attempt of a course: the one whose grade counts.
def _latest_graded(attempts: list[Attempt]) -> Attempt | None:
    graded = [a for a in attempts if a.status == "completed"]
    return max(graded, key=lambda a: _term_key(a.term)) if graded else None


# The student's standing in one course: the latest graded attempt counts, and a course still
# being taken shows as in progress unless it is already passed.
def _course_state(course: CatalogCourse, attempts: list[Attempt]) -> AuditCourse:
    current = [a for a in attempts if a.status == "in_progress"]
    latest = _latest_graded(attempts)
    if latest and latest.grade != "F":
        state, shown = "passed", latest
    elif current:
        state, shown = "in_progress", max(current, key=lambda a: _term_key(a.term))
    elif latest:
        state, shown = "failed", latest
    else:
        state, shown = "not_taken", None
    return AuditCourse(
        code=course.code,
        title=course.title,
        credits=course.credits,
        state=state,
        grade=shown.grade if shown else None,
        term=shown.term if shown else None,
    )


# complete once the required credits are earned, remaining until anything is started.
def _status(required: int, earned: int, in_progress: int) -> AuditStatus:
    if earned >= required:
        return "complete"
    if earned or in_progress:
        return "in_progress"
    return "remaining"


# Credits earned and in progress across a list of audited courses.
def _credit_totals(courses: list[AuditCourse]) -> tuple[int, int]:
    earned = sum(c.credits for c in courses if c.state == "passed")
    in_progress = sum(c.credits for c in courses if c.state == "in_progress")
    return earned, in_progress


# The cumulative GPA from the latest graded attempt of each course, so an F keeps counting
# while its retake is in progress. P has no grade points.
def _gpa(graded: list[tuple[int, str]], source: AuditSource) -> GpaAudit:
    graded = [(credits, grade) for credits, grade in graded if grade in GRADE_POINTS]
    credits = sum(credits for credits, _ in graded)
    points = sum(GRADE_POINTS[grade] * credits for credits, grade in graded)
    gpa = round(points / credits, 2) if credits else None
    return GpaAudit(
        gpa=gpa,
        graded_credits=credits,
        minimum=GPA_MINIMUM,
        meets_minimum=None if gpa is None else gpa >= GPA_MINIMUM,
        source=source.model_copy(update={"section": "Grades and GPA"}),
    )


# The audit from plain data, so the what-if planner can run it on a changed plan.
def build_audit(
    *,
    program: str,
    total_credits: int,
    source: AuditSource,
    requirements: list[tuple[str, int]],
    catalog: list[CatalogCourse],
    attempts: list[Attempt],
    record_source: str | None = None,
) -> GraduationAudit:
    by_code: dict[str, list[Attempt]] = {}
    for attempt in attempts:
        by_code.setdefault(attempt.code, []).append(attempt)
    audited = [(c.requirement, _course_state(c, by_code.get(c.code, []))) for c in catalog]
    group_source = source.model_copy(update={"section": "Requirement groups"})

    groups = []
    for name, required in requirements:
        courses = [course for group, course in audited if group == name]
        earned, in_progress = _credit_totals(courses)
        groups.append(
            RequirementAudit(
                name=name,
                status=_status(required, earned, in_progress),
                required_credits=required,
                earned_credits=earned,
                in_progress_credits=in_progress,
                courses=courses,
                source=group_source,
            )
        )

    # Taken courses the catalog does not place in a group still count toward the total.
    loose = [c for group, c in audited if group is None and c.state != "not_taken"]
    if loose:
        earned, in_progress = _credit_totals(loose)
        groups.append(
            RequirementAudit(
                name=UNASSIGNED,
                status="unresolved",
                required_credits=0,
                earned_credits=earned,
                in_progress_credits=in_progress,
                courses=loose,
                source=group_source,
            )
        )

    all_courses = [course for _, course in audited]
    earned, in_progress = _credit_totals(all_courses)
    return GraduationAudit(
        program=program,
        curriculum_version=source.version,
        record_source=record_source,
        requirements=groups,
        credits=CreditsAudit(
            status=_status(total_credits, earned, in_progress),
            required_credits=total_credits,
            earned_credits=earned,
            in_progress_credits=in_progress,
            source=source.model_copy(update={"section": "Graduation credits"}),
        ),
        gpa=_gpa(
            [
                (c.credits, latest.grade)
                for c in catalog
                if (latest := _latest_graded(by_code.get(c.code, []))) and latest.grade
            ],
            source,
        ),
    )


# GET /me/audit: read the signed-in student's record and curriculum, then audit it.
def get_audit(db: Session, student_id: str) -> GraduationAudit:
    student = db.get(Student, int(student_id))
    if student is None or student.credentials is None:
        raise UnauthorizedError("Missing or invalid token")
    curriculum = student.curriculum
    if curriculum is None:
        raise NotFoundError("Student record is not set up")
    program = curriculum.program

    requirements = db.execute(
        select(Requirement.name, Requirement.min_credits)
        .where(Requirement.curriculum_id == curriculum.id)
        .order_by(Requirement.id)
    ).all()
    catalog = db.execute(
        select(Course.code, Course.title, CurriculumCourse.credits, Requirement.name)
        .join(CurriculumCourse, CurriculumCourse.course_id == Course.id)
        .outerjoin(Requirement, Requirement.id == CurriculumCourse.requirement_id)
        .where(CurriculumCourse.curriculum_id == curriculum.id)
        .order_by(Course.code)
    ).all()
    attempts = db.execute(
        select(Course.code, Enrollment.term, Enrollment.status, Enrollment.grade)
        .join(Course, Course.id == Enrollment.course_id)
        .where(Enrollment.student_id == student.id)
    ).all()

    return build_audit(
        program=program.name,
        total_credits=program.total_credits,
        source=AuditSource(
            document=f"{program.name} bylaws",
            version=curriculum.version,
            effective_from=curriculum.effective_from,
            section="",
        ),
        requirements=[(name, credits) for name, credits in requirements],
        catalog=[CatalogCourse(*row) for row in catalog],
        attempts=[Attempt(*row) for row in attempts],
        record_source=student.record_source,
    )
