from datetime import date

import pytest
from sqlalchemy import select

from app.core.errors import NotFoundError
from app.db.models import Course, Curriculum, Enrollment, Faculty, Program, Student
from app.db.student_repository import StudentRepository


def _ensure_faculty(db) -> Faculty:
    faculty = db.scalar(
        select(Faculty).where(
            Faculty.name == "Faculty of Information Technology and Computer Science"
        )
    )
    if faculty is None:
        faculty = Faculty(name="Faculty of Information Technology and Computer Science")
        db.add(faculty)
        db.flush()
    return faculty


def _ensure_program(db) -> Program:
    faculty = _ensure_faculty(db)
    program = db.scalar(
        select(Program).where(
            Program.faculty_id == faculty.id,
            Program.name == "BSc Artificial Intelligence",
        )
    )
    if program is None:
        program = Program(
            faculty_id=faculty.id,
            name="BSc Artificial Intelligence",
            total_credits=136,
        )
        db.add(program)
        db.flush()
    return program


def _ensure_curriculum(db, *, version: str, effective_from: date) -> Curriculum:
    program = _ensure_program(db)
    curriculum = db.scalar(
        select(Curriculum).where(
            Curriculum.program_id == program.id,
            Curriculum.version == version,
        )
    )
    if curriculum is None:
        curriculum = Curriculum(
            program_id=program.id,
            version=version,
            effective_from=effective_from,
        )
        db.add(curriculum)
        db.flush()
    return curriculum


def _ensure_course(db, *, code: str, title: str, credits: int = 3) -> Course:
    course = db.scalar(select(Course).where(Course.code == code))
    if course is None:
        course = Course(code=code, title=title)
        # Credit hours move from the course to the curriculum. Until that lands, the column is
        # required on the course, so it is set only when the model still has it.
        if hasattr(Course, "credits"):
            course.credits = credits
        db.add(course)
        db.flush()
    return course


def test_get_student_data_reads_real_record_for_student(db) -> None:
    curriculum = _ensure_curriculum(db, version="2019", effective_from=date(2019, 9, 1))
    course_1 = _ensure_course(
        db, code="CSCI 207", title="Introduction to Data Structures and Algorithms"
    )
    course_2 = _ensure_course(db, code="AIS 201", title="Introduction to Artificial Intelligence")

    student = Student(
        student_no="20260001",
        name="Test Student",
        curriculum_id=curriculum.id,
        record_source="self",
    )
    db.add(student)
    db.flush()
    db.add_all(
        [
            Enrollment(
                student_id=student.id,
                course_id=course_1.id,
                term="Fall 2025",
                grade="B",
                status="completed",
            ),
            Enrollment(
                student_id=student.id,
                course_id=course_2.id,
                term="Spring 2026",
                grade=None,
                status="in_progress",
            ),
        ]
    )
    db.flush()

    data = StudentRepository.getStudentData(student.id, session=db)

    assert data["student_id"] == str(student.id)
    assert data["program"] == "BSc Artificial Intelligence"
    assert data["program_code"] == "bsc-ai"
    assert data["curriculum_version"] == "2019"
    assert data["courses"] == [
        {
            "code": "CSCI 207",
            "title": "Introduction to Data Structures and Algorithms",
            "term": "Fall 2025",
            "grade": "B",
            "status": "completed",
        },
        {
            "code": "AIS 201",
            "title": "Introduction to Artificial Intelligence",
            "term": "Spring 2026",
            "grade": None,
            "status": "in_progress",
        },
    ]


def test_get_student_data_uses_curriculum_student_follows_not_newest(db) -> None:
    old = _ensure_curriculum(db, version="2019", effective_from=date(2019, 9, 1))
    _ensure_curriculum(db, version="2023", effective_from=date(2023, 9, 1))

    student = Student(name="Old Curriculum Student", curriculum_id=old.id, record_source="self")
    db.add(student)
    db.flush()

    data = StudentRepository.getStudentData(str(student.id), session=db)

    assert data["curriculum_version"] == "2019"
    assert data["program_code"] == "bsc-ai"
    assert data["courses"] == []


def test_get_student_data_raises_for_unknown_student(db) -> None:
    with pytest.raises(NotFoundError):
        StudentRepository.getStudentData(999999999, session=db)


def test_get_student_data_raises_when_student_has_no_curriculum(db) -> None:
    student = Student(name="No Curriculum Yet", record_source="self")
    db.add(student)
    db.flush()

    with pytest.raises(NotFoundError):
        StudentRepository.getStudentData(student.id, session=db)


def test_program_code_mapping_covers_all_itcs_programs() -> None:
    from app.db.student_repository import _program_code

    assert _program_code("BSc Artificial Intelligence") == "bsc-ai"
    assert _program_code("BSc Biomedical Informatics") == "bsc-bi"
    assert _program_code("BSc Computer Science") == "bsc-cs"
