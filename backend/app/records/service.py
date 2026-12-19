"""Record logic.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

import re
from collections import Counter

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.catalog.service import cohort_curriculum, get_curriculum
from app.core.errors import AppError, NotFoundError, UnauthorizedError
from app.db.models import (
    Course,
    Curriculum,
    CurriculumCourse,
    Enrollment,
    Program,
    Student,
    TranscriptTerm,
)
from app.records.reminders import transcript_reminder_term
from app.records.schemas import (
    CourseSuggestion,
    Profile,
    ProfileIn,
    RecordCourse,
    StudentRecord,
    StudentRecordIn,
    Transcript,
    TranscriptPreview,
)
from app.records.transcript import extract_transcript


# Manual edits replace manual rows. Confirmed attempts belong to the uploaded reports.
def save_record(db: Session, student_id: str, record: StudentRecordIn) -> StudentRecord:
    student = _student(db, student_id)
    program = db.get(Program, record.program_id)
    if program is None or program.faculty_id != record.faculty_id:
        raise NotFoundError("Program not found in this faculty")
    version = cohort_curriculum(program.name, student.student_no) or record.curriculum_version
    curriculum = get_curriculum(db, record.program_id, version)

    course_ids = {c.code: c.id for c in _catalog(db, curriculum.id).values()}
    unknown = sorted({course.code for course in record.courses} - course_ids.keys())
    if unknown:
        raise AppError(
            f"Not in this curriculum: {', '.join(unknown)}",
            code="unknown_course",
            status_code=422,
        )
    repeated = [
        f"{code} ({term})"
        for (code, term), times in Counter((c.code, c.term) for c in record.courses).items()
        if times > 1
    ]
    if repeated:
        raise AppError(
            f"Listed twice in the same term: {', '.join(repeated)}",
            code="duplicate_course",
            status_code=422,
        )

    imported = db.execute(
        select(Enrollment, Course.code)
        .join(Course)
        .where(Enrollment.student_id == student.id, Enrollment.reported_credits.is_not(None))
    ).all()
    if imported and (student.curriculum_id != curriculum.id or record.source == "sample"):
        raise AppError("This would replace confirmed transcripts", status_code=409)
    manual = {(c.code, c.term): c for c in record.courses}
    courses = list(record.courses)
    for attempt, code in imported:
        saved = RecordCourse(
            code=code, term=attempt.term, grade=attempt.grade, status=attempt.status
        )
        submitted = manual.pop((code, attempt.term), None)
        if submitted is None:
            courses.append(saved)
        elif submitted != saved:
            raise AppError("Correct this grade through the transcript review", status_code=409)

    db.execute(
        delete(Enrollment).where(
            Enrollment.student_id == student.id, Enrollment.reported_credits.is_(None)
        )
    )
    db.add_all(
        Enrollment(
            student_id=student.id,
            course_id=course_ids[course.code],
            term=course.term,
            status=course.status,
            grade=course.grade,
        )
        for course in manual.values()
    )
    student.curriculum_id = curriculum.id
    student.record_source = record.source
    db.commit()
    return StudentRecord(
        **record.model_dump(exclude={"courses", "curriculum_version"}),
        curriculum_version=curriculum.version,
        courses=courses,
    )


# The student behind the token; a token for a deleted account is no longer valid.
def _student(db: Session, student_id: str) -> Student:
    student = db.get(Student, int(student_id))
    if student is None or student.credentials is None:
        raise UnauthorizedError("Missing or invalid token")
    return student


# The profile as the API returns it.
def _profile(db: Session, student: Student) -> Profile:
    curriculum = student.curriculum
    return Profile(
        email=student.credentials.email,
        name=student.name,
        student_no=student.student_no,
        program=curriculum.program.name if curriculum else None,
        curriculum_version=curriculum.version if curriculum else None,
        record_source=student.record_source,
        transcript_reminder_term=transcript_reminder_term(db, student),
    )


# GET /me: the signed-in student's own profile.
def get_profile(db: Session, student_id: str) -> Profile:
    return _profile(db, _student(db, student_id))


# PUT /me/profile: save the student's name and university ID. An ID can belong to one
# account only.
def save_profile(db: Session, student_id: str, body: ProfileIn) -> Profile:
    student = _student(db, student_id)
    owner = db.scalar(select(Student.id).where(Student.student_no == body.student_no))
    if owner is not None and owner != student.id:
        raise AppError(
            "This student ID is already linked to another account.",
            code="student_no_taken",
            status_code=409,
        )
    student.name = body.name
    student.student_no = body.student_no
    db.commit()
    return _profile(db, student)


def _curriculum_id(db: Session, student: Student, curriculum_id: int | None) -> int:
    selected = curriculum_id or student.curriculum_id
    if not selected:
        raise AppError("Select a curriculum first", status_code=422)
    curriculum = db.get(Curriculum, selected)
    if not curriculum:
        raise AppError("Unknown curriculum", status_code=422)
    version = cohort_curriculum(curriculum.program.name, student.student_no)
    if version:
        selected = get_curriculum(db, curriculum.program_id, version).id
    if (
        student.curriculum_id
        and student.record_source != "sample"
        and selected != student.curriculum_id
    ):
        raise AppError("Your saved record uses a different curriculum.", status_code=409)
    return selected


def _catalog(db: Session, selected: int) -> dict[str, Course]:
    courses = db.scalars(
        select(Course).join(CurriculumCourse).where(CurriculumCourse.curriculum_id == selected)
    )
    catalog = {"".join(c.code.upper().split()): c for c in courses}
    if not catalog:
        raise AppError("No courses found for this curriculum", status_code=422)
    return catalog


def _match_course(code: str, catalog: dict[str, Course]) -> Course | None:
    key = "".join(code.upper().split())
    if key in catalog:
        return catalog[key]
    if "/" in key:
        first, alternate = key.split("/", 1)
        prefix = re.match(r"[A-Z]+", first)
        if prefix and alternate and alternate[0].isdigit():
            matches = [catalog[k] for k in {first, prefix[0] + alternate} if k in catalog]
            return matches[0] if len(matches) == 1 else None
    if len(key) >= 2 and key[-1].isalpha() and key[-2].isdigit():
        return catalog.get(key[:-1])
    return None


def _suggest_courses(title: str, catalog: dict[str, Course]) -> list[Course]:
    def words(name: str) -> set[str]:
        return set(re.findall(r"\w+", name.casefold())) - {"and", "to", "of", "the"}

    source = words(title)
    matches = []
    for course in catalog.values():
        target = words(course.title)
        shared = len(source & target)
        if (source and source == target) or (
            shared >= 2 and shared / max(len(source), len(target)) >= 2 / 3
        ):
            matches.append(course)
    return matches


def preview_transcript(
    db: Session, student_id: str, pdf: bytes, curriculum_id: int | None
) -> TranscriptPreview:
    student = _student(db, student_id)
    report = extract_transcript(pdf)
    selected = _curriculum_id(db, student, curriculum_id)
    catalog = _catalog(db, selected)
    unmatched = []
    suggestions = {}
    for row in report.courses:
        course = _match_course(row.code, catalog)
        if course:
            row.code = course.code
        else:
            unmatched.append(row.code)
            candidates = _suggest_courses(row.title, catalog)
            if candidates:
                suggestions[row.code] = [
                    CourseSuggestion(code=c.code, title=c.title) for c in candidates
                ]
    return TranscriptPreview(
        **report.model_dump(),
        curriculum_id=selected,
        curriculum_version=db.get(Curriculum, selected).version,
        unmatched_codes=unmatched,
        suggestions=suggestions,
    )


def confirm_transcript(
    db: Session, student_id: str, report: Transcript, curriculum_id: int | None
) -> Transcript:
    student = _student(db, student_id)
    selected = _curriculum_id(db, student, curriculum_id)
    catalog = _catalog(db, selected)
    matched = {}
    for row in report.courses:
        course = _match_course(row.code, catalog)
        if not course and row.confirmed_code:
            course = next(
                (c for c in _suggest_courses(row.title, catalog) if c.code == row.confirmed_code),
                None,
            )
        if not course:
            raise AppError(
                "Confirm, correct or remove unmatched courses before saving", status_code=422
            )
        if course.id in matched:
            raise AppError("Duplicate course in this term", status_code=422)
        row.code = course.code
        matched[course.id] = row

    if student.record_source == "sample":
        db.execute(delete(Enrollment).where(Enrollment.student_id == student.id))
    existing = db.scalars(
        select(Enrollment).where(
            Enrollment.student_id == student.id, Enrollment.term == report.term
        )
    )
    attempts = {item.course_id: item for item in existing}
    for course_id, row in matched.items():
        attempt = attempts.get(course_id)
        if attempt is None:
            attempt = Enrollment(student_id=student.id, course_id=course_id, term=report.term)
            db.add(attempt)
        attempt.reported_credits = row.credits
        if row.grade == "W":
            attempt.status = "withdrawn"
        elif row.grade in (None, "I", "IP"):
            attempt.status = "in_progress"
        else:
            attempt.status = "completed"
        attempt.grade = row.grade if attempt.status == "completed" else None

    db.merge(TranscriptTerm(student_id=student.id, **report.model_dump(exclude={"courses"})))
    student.curriculum_id = selected
    student.record_source = "self"
    db.commit()
    return report
