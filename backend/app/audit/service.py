"""Graduation audit logic.

Plain Python, no FastAPI imports, callable from tests and other modules (the Home dashboard and
the what-if planner reuse `build_audit`).

Rules from the bylaws (AI 2019, Articles 21 to 23):
- Grade points per credit hour: A 4.00 down to F 0.00. D is the lowest pass.
- An F counts in the GPA but earns no credits. When a course is repeated, only the latest attempt
  counts.
- P (pass) and W (withdrawn) are left out of the GPA.
- Graduation needs a cumulative GPA of at least 2.00.

Elective choices (from the catalog's elective rules): an elective counts toward its group only up
to what the choice needs (its credits, or its number of courses for "choose N"). A course listed by
two choices fills the first one with room. Where a requirement offers tracks, the track with the
most progress counts and the courses of the others are extra.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.schemas import (
    AuditCourse,
    AuditSource,
    AuditStatus,
    CreditsAudit,
    ElectiveAudit,
    GpaAudit,
    GraduationAudit,
    RequirementAudit,
)
from app.core.errors import NotFoundError, UnauthorizedError
from app.db.models import (
    Course,
    CurriculumCourse,
    ElectiveGroup,
    ElectiveGroupCourse,
    ElectiveGroupPrefix,
    Enrollment,
    Requirement,
    Student,
)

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


# One elective choice of the curriculum: "4 credits from these courses", "choose 1", or "any
# NSCI course". `compulsory` courses are needed on top of the elective credits.
@dataclass
class ElectiveRule:
    name: str
    required_credits: int
    required_courses: int | None = None
    track: str | None = None
    courses: list[str] = field(default_factory=list)
    compulsory: list[str] = field(default_factory=list)
    prefixes: list[str] = field(default_factory=list)

    # Whether a course can fill this choice as one of its electives.
    def accepts(self, code: str) -> bool:
        return code in self.courses or code.split()[0] in self.prefixes

    # Whether a course belongs to this choice at all, as an elective or a compulsory part.
    def lists(self, code: str) -> bool:
        return self.accepts(code) or code in self.compulsory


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


# Credits earned and in progress across a list of audited courses, leaving out extra electives.
def _credit_totals(courses: list[AuditCourse]) -> tuple[int, int]:
    earned = sum(c.credits for c in courses if c.state == "passed" and c.counted)
    in_progress = sum(c.credits for c in courses if c.state == "in_progress" and c.counted)
    return earned, in_progress


# The requirement group an elective choice belongs to: the one most of its courses are in.
def _home(rule: ElectiveRule, catalog: list[CatalogCourse]) -> str | None:
    groups = Counter(c.requirement for c in catalog if c.requirement and rule.lists(c.code))
    return groups.most_common(1)[0][0] if groups else None


# Of the choices that are tracks, keep the one the student has made most progress in (the first
# track when nothing is started yet); choices without a track always stay.
def _chosen(rules: list[ElectiveRule], courses: list[AuditCourse]) -> list[ElectiveRule]:
    tracks = [rule for rule in rules if rule.track]
    if not tracks:
        return rules

    # Credits passed or in progress among a track's courses.
    def progress(rule: ElectiveRule) -> int:
        return sum(c.credits for c in courses if c.state != "not_taken" and rule.lists(c.code))

    best = max(tracks, key=progress)
    return [rule for rule in rules if not rule.track or rule is best]


# Whether a choice still needs more: credits, or courses for "choose N".
def _has_room(rule: ElectiveRule, credits: int, count: int) -> bool:
    if rule.required_courses is not None:
        return count < rule.required_courses
    return credits < rule.required_credits


# Fill a requirement's elective choices from the student's courses, passed ones first, then
# those in progress. Updates each course's `elective` and `counted` in place.
def _fill_electives(
    courses: list[AuditCourse], rules: list[ElectiveRule], source: AuditSource
) -> list[ElectiveAudit]:
    chosen = _chosen(rules, courses)
    filled = {rule.name: {"passed": [], "in_progress": []} for rule in chosen}
    for course in courses:
        listed = [rule for rule in rules if rule.lists(course.code)]
        if not listed:
            continue
        accepting = [rule for rule in chosen if rule.accepts(course.code)]
        course.elective = (accepting or listed)[0].name
        if any(course.code in rule.compulsory for rule in chosen):
            continue
        if course.state not in ("passed", "in_progress"):
            continue
        course.counted = False
        for rule in accepting:
            taken = filled[rule.name]["passed"] + filled[rule.name]["in_progress"]
            if _has_room(rule, sum(c.credits for c in taken), len(taken)):
                filled[rule.name][course.state].append(course)
                course.elective, course.counted = rule.name, True
                break

    results = []
    for rule in chosen:
        passed, current = filled[rule.name]["passed"], filled[rule.name]["in_progress"]
        earned, in_progress = sum(c.credits for c in passed), sum(c.credits for c in current)
        compulsory = [c for c in courses if c.code in rule.compulsory]
        done = not _has_room(rule, earned, len(passed)) and all(
            c.state == "passed" for c in compulsory
        )
        started = passed or current or any(c.state != "not_taken" for c in compulsory)
        results.append(
            ElectiveAudit(
                name=rule.name,
                status="complete" if done else "in_progress" if started else "remaining",
                track=rule.track,
                required_credits=rule.required_credits,
                required_courses=rule.required_courses,
                earned_credits=earned,
                in_progress_credits=in_progress,
                earned_courses=len(passed),
                compulsory=rule.compulsory,
                source=source,
            )
        )
    return results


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
    electives: Sequence[ElectiveRule] = (),
    record_source: str | None = None,
) -> GraduationAudit:
    by_code: dict[str, list[Attempt]] = {}
    for attempt in attempts:
        by_code.setdefault(attempt.code, []).append(attempt)
    audited = [(c.requirement, _course_state(c, by_code.get(c.code, []))) for c in catalog]
    group_source = source.model_copy(update={"section": "Requirement groups"})
    elective_source = source.model_copy(update={"section": "Elective choices"})
    homes = {rule.name: _home(rule, catalog) for rule in electives}

    groups = []
    for name, required in requirements:
        courses = [course for group, course in audited if group == name]
        rules = [rule for rule in electives if homes[rule.name] == name]
        choices = _fill_electives(courses, rules, elective_source)
        earned, in_progress = _credit_totals(courses)
        status = _status(required, earned, in_progress)
        if status == "complete" and any(choice.status != "complete" for choice in choices):
            status = "in_progress"
        groups.append(
            RequirementAudit(
                name=name,
                status=status,
                required_credits=required,
                earned_credits=earned,
                in_progress_credits=in_progress,
                courses=courses,
                electives=choices,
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


# The signed-in student's record and curriculum, read from PostgreSQL as `build_audit` takes
# them. The what-if planner reads the same, then changes a copy.
def audit_inputs(db: Session, student_id: str) -> dict[str, Any]:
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
    rules = {
        group.id: ElectiveRule(
            group.name, group.required_credits, group.required_courses, group.track
        )
        for group in db.scalars(
            select(ElectiveGroup)
            .where(ElectiveGroup.curriculum_id == curriculum.id)
            .order_by(ElectiveGroup.id)
        )
    }
    for group_id, code, role in db.execute(
        select(ElectiveGroupCourse.elective_group_id, Course.code, ElectiveGroupCourse.role)
        .join(Course, Course.id == ElectiveGroupCourse.course_id)
        .where(ElectiveGroupCourse.elective_group_id.in_(rules))
        .order_by(Course.code)
    ):
        (rules[group_id].compulsory if role == "compulsory" else rules[group_id].courses).append(
            code
        )
    for group_id, prefix in db.execute(
        select(ElectiveGroupPrefix.elective_group_id, ElectiveGroupPrefix.prefix).where(
            ElectiveGroupPrefix.elective_group_id.in_(rules)
        )
    ):
        rules[group_id].prefixes.append(prefix)

    return dict(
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
        electives=list(rules.values()),
        record_source=student.record_source,
    )


# GET /me/audit: read the signed-in student's record and curriculum, then audit it.
def get_audit(db: Session, student_id: str) -> GraduationAudit:
    return build_audit(**audit_inputs(db, student_id))
