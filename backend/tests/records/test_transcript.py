from datetime import date

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.service import create_access_token
from app.db.models import (
    Base,
    Course,
    CoursePrerequisite,
    Curriculum,
    CurriculumCourse,
    Enrollment,
    Program,
    Requirement,
    Student,
    StudentCredential,
    TranscriptTerm,
)
from app.db.session import get_db
from app.db.student_repository import StudentRepository
from app.records.transcript import MAX_TRANSCRIPT_BYTES, parse_transcript

AUTH = {"Authorization": f"Bearer {create_access_token(1)}"}
URL = "/me/transcripts"


def report(season="Fall", grade="F"):
    def row(*values):
        return "".join(f"{v:<14}" for v in values).rstrip()

    return "\n".join(
        [
            f"Grades Report for 2025/{season}",
            "Credits Attemped 3.00 GPA Term 0.00",
            "Earned 0.00 Overall 2.50",
            row(
                "Course",
                "Subtype",
                "Section",
                "Credits",
                "Quality",
                "Midterm",
                "Projected",
                "Final Grade",
            ),
            row("CS101i: Test", "Lab", "01B", "1.00", "4.00", "", "", "A"),
            row("CS101i: Test", "Tutorial", "01A", "0", "0"),
            row("CS101i: Test", "Lecture", "01", "3.00", "0.00", "C", "B", grade),
            "continued",
            "title",
            "",
            "Awards",
        ]
    )


@pytest.mark.parametrize("season", ["Fall", "Spring", "Summer"])
def test_lecture_only(season):
    parsed = parse_transcript(report(season))
    assert parsed.term == f"{season} 2025"
    assert parsed.term_gpa == 0 and parsed.overall_gpa == 2.5
    assert parsed.attempted_credits == 3 and parsed.earned_credits == 0
    assert len(parsed.courses) == 1
    lecture = parsed.courses[0]
    assert lecture.title == "Test continued title"
    assert (lecture.code, lecture.grade, lecture.credits) == (
        "CS 101i",
        "F",
        3,
    )
    assert parse_transcript(report(grade="")).courses[0].grade is None


@pytest.fixture
def records(client):
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    models = [
        Student,
        StudentCredential,
        Course,
        CoursePrerequisite,
        CurriculumCourse,
        Enrollment,
        TranscriptTerm,
        Curriculum,
        Program,
        Requirement,
    ]
    Base.metadata.create_all(engine, tables=[model.__table__ for model in models])
    with Session(engine) as db:
        db.add_all(
            [
                Student(
                    id=1, credentials=StudentCredential(email="test@example.org", password_hash="x")
                ),
                Course(id=1, code="CS 101i", title="Test"),
                Course(id=2, code="CS 101", title="Other"),
                Program(id=1, faculty_id=1, name="BSc Artificial Intelligence", total_credits=136),
                Curriculum(id=1, program_id=1, version="2025", effective_from=date(2025, 9, 1)),
                Curriculum(id=2, program_id=1, version="2019", effective_from=date(2019, 9, 1)),
                CurriculumCourse(curriculum_id=1, course_id=1, credits=3),
                CurriculumCourse(curriculum_id=2, course_id=2, credits=3),
            ]
        )
        db.commit()
        client.app.dependency_overrides[get_db] = lambda: db
        try:
            yield db
        finally:
            del client.app.dependency_overrides[get_db]


def test_summer_report_accepts_a_graded_standalone_practical():
    parsed = parse_transcript(report("Summer", "A+").replace("Lecture  ", "Practical"))

    assert parsed.term == "Summer 2025"
    assert [(course.code, course.grade) for course in parsed.courses] == [("CS 101i", "A+")]


def test_preview_matches_one_catalog_code_from_a_combined_label(client, records, monkeypatch):
    parsed = parse_transcript(
        report("Spring").replace("CS101i: ", "CS101/102:").replace("Test", "IT")
    )
    monkeypatch.setattr("app.records.service.extract_transcript", lambda pdf: parsed)
    headers = {**AUTH, "Content-Type": "application/pdf"}

    response = client.post(URL + "/preview?curriculum_id=2", headers=headers, content=b"pdf")

    assert response.status_code == 200
    assert response.json()["courses"][0]["code"] == "CS 101"


def test_preview_and_confirm(client, records, monkeypatch):
    parsed = parse_transcript(report())
    monkeypatch.setattr(
        "app.records.service.extract_transcript", lambda pdf: parsed.model_copy(deep=True)
    )
    headers = {**AUTH, "Content-Type": "application/pdf"}
    res = client.post(URL + "/preview?curriculum_id=2", headers=headers, content=b"pdf")
    assert res.json()["unmatched_codes"] == []
    assert res.json()["courses"][0]["code"] == "CS 101"
    unknown = res.json()
    unknown["courses"][0]["code"] = "CS 999i"
    assert client.put(URL + "?curriculum_id=2", headers=AUTH, json=unknown).status_code == 422
    res = client.post(URL + "/preview?curriculum_id=1", headers=headers, content=b"pdf")
    body = res.json()
    assert body["unmatched_codes"] == []
    assert body["suggestions"] == {}
    assert body["courses"][0]["code"] == "CS 101i"
    assert records.get(Student, 1).curriculum_id is None
    assert records.scalar(select(Enrollment)) is None
    assert records.scalar(select(TranscriptTerm)) is None
    assert client.put(URL + "?curriculum_id=1", headers=AUTH, json=body).status_code == 200
    assert client.put(URL + "?curriculum_id=2", headers=AUTH, json=body).status_code == 409
    assert client.put(URL, headers=AUTH, json=body).status_code == 200
    body["term"] = "Spring 2026"
    assert client.put(URL, headers=AUTH, json=body).status_code == 200
    body["term"] = "Summer 2026"
    body["courses"][0]["grade"] = "C"
    body["term_gpa"] = 2
    assert client.put(URL, headers=AUTH, json=body).status_code == 200
    grades = dict(records.execute(select(Enrollment.term, Enrollment.grade)).all())
    assert grades == {"Fall 2025": "F", "Spring 2026": "F", "Summer 2026": "C"}
    assert len(records.scalars(select(Enrollment)).all()) == 3
    assert records.get(TranscriptTerm, (1, "Fall 2025")).term_gpa == 0
    assert records.get(TranscriptTerm, (1, "Summer 2026")).term_gpa == 2


def test_ai_2024_uses_2019_for_preview_and_save(client, records, monkeypatch):
    records.get(Student, 1).student_no = "240000001"
    records.commit()
    parsed = parse_transcript(report())
    monkeypatch.setattr("app.records.service.extract_transcript", lambda pdf: parsed)
    headers = {**AUTH, "Content-Type": "application/pdf"}
    preview = client.post(
        URL + "/preview?program_id=1&version=2025", headers=headers, content=b"pdf"
    )
    assert preview.json()["curriculum_id"] == 2
    assert preview.json()["curriculum_version"] == "2019"
    assert preview.json()["courses"][0]["code"] == "CS 101"
    assert records.get(Student, 1).curriculum_id is None
    saved = client.put(
        URL,
        params={"curriculum_id": preview.json()["curriculum_id"]},
        headers=AUTH,
        json=preview.json(),
    )
    assert saved.status_code == 200
    assert records.get(Student, 1).curriculum_id == 2
    assert records.scalar(select(Enrollment.course_id)) == 2


def test_title_requires_confirmation_in_selected_curriculum(client, records, monkeypatch):
    records.get(Course, 1).title = "Data Analysis"
    records.get(Course, 2).title = "Data Analysis"
    records.commit()
    parsed = parse_transcript(report())
    parsed.courses[0].code = "CS 999"
    parsed.courses[0].title = "Introduction to Data Analysis"
    monkeypatch.setattr("app.records.service.extract_transcript", lambda pdf: parsed)
    headers = {**AUTH, "Content-Type": "application/pdf"}
    body = client.post(URL + "/preview?curriculum_id=1", headers=headers, content=b"pdf").json()
    assert body["unmatched_codes"] == ["CS 999"]
    assert body["suggestions"] == {"CS 999": [{"code": "CS 101i", "title": "Data Analysis"}]}
    lecture = body["courses"][0]
    assert lecture["code"] == "CS 999" and lecture["confirmed_code"] is None
    url = URL + "?curriculum_id=1"
    assert client.put(url, headers=AUTH, json=body).status_code == 422
    lecture["confirmed_code"] = "CS 101"
    assert client.put(url, headers=AUTH, json=body).status_code == 422
    assert records.scalar(select(Enrollment)) is None
    assert records.scalar(select(TranscriptTerm)) is None
    lecture["confirmed_code"] = "CS 101i"
    assert client.put(url, headers=AUTH, json=body).status_code == 200
    assert records.scalar(select(Enrollment.course_id)) == 1


def test_manual_edits_preserve_imported_attempts_and_gpa(client, records):
    transcript = parse_transcript(report()).model_dump()
    url = URL + "?curriculum_id=1"
    assert client.put(url, headers=AUTH, json=transcript).status_code == 200
    body = {
        "faculty_id": 1,
        "program_id": 1,
        "curriculum_version": "2025",
        "courses": [
            {"code": "CS 101i", "term": "Spring 2026", "status": "completed", "grade": "A+"}
        ],
    }
    response = client.put("/me/record", headers=AUTH, json=body)
    assert response.status_code == 200
    saved = response.json()
    assert len(saved["courses"]) == 2
    assert client.put("/me/record", headers=AUTH, json=saved).status_code == 200
    saved["courses"][1]["grade"] = "B"
    assert client.put("/me/record", headers=AUTH, json=saved).status_code == 409
    body.update(source="sample", courses=[])
    assert client.put("/me/record", headers=AUTH, json=body).status_code == 409
    attempts = {a.term: a for a in records.scalars(select(Enrollment))}
    assert attempts["Spring 2026"].grade == "A+"
    original = attempts["Fall 2025"]
    assert (original.grade, original.reported_credits) == ("F", 3)
    assert records.get(TranscriptTerm, (1, "Fall 2025")).overall_gpa == 2.5


@pytest.mark.parametrize(
    "grade,status",
    [("W", "withdrawn"), ("I", "in_progress"), ("IP", "in_progress"), ("A+", "completed")],
)
def test_transcript_status(client, records, grade, status):
    report_data = parse_transcript(report(grade=grade)).model_dump()
    response = client.put(URL + "?curriculum_id=1", headers=AUTH, json=report_data)
    assert response.status_code == 200
    saved = records.scalar(select(Enrollment))
    assert saved.status == status
    assert saved.grade == (grade if status == "completed" else None)


def test_student_gpa_history_uses_term_order_and_only_own_reports(client, records):
    records.add(Student(id=2, curriculum_id=1))
    records.commit()
    empty = StudentRepository.getStudentData(2, session=records)
    assert empty["overall_gpa"] is None and empty["term_history"] == []

    body = parse_transcript(report()).model_dump()
    for term, gpa in [
        ("Fall 2025", 3.2),
        ("Fall 2024", 2.1),
        ("Summer 2025", 3),
        ("Spring 2025", 2.6),
    ]:
        body.update(term=term, overall_gpa=gpa)
        assert client.put(URL + "?curriculum_id=1", headers=AUTH, json=body).status_code == 200
    data = StudentRepository.getStudentData("1", session=records)
    assert data["overall_gpa"] == 3.2
    assert [row["term"] for row in data["term_history"]] == [
        "Fall 2024",
        "Spring 2025",
        "Summer 2025",
        "Fall 2025",
    ]
    assert data["term_history"][0] == {
        "term": "Fall 2024",
        "term_gpa": 0,
        "overall_gpa": 2.1,
        "attempted_credits": 3,
        "earned_credits": 0,
    }
    assert len(data["courses"]) == 4
    assert StudentRepository.getStudentData(2, session=records)["term_history"] == []


@pytest.mark.parametrize(
    ("prefix", "version", "expected_course"),
    [("24", "2019", "CS 101"), ("25", "22-23", "CS 101i")],
)
def test_onboarding_returns_only_the_cohort_catalog(
    client, records, prefix, version, expected_course
):
    records.get(Student, 1).student_no = prefix + "0000001"
    records.get(Curriculum, 1).version = "22-23"
    records.commit()

    response = client.get("/catalog/programs/1/onboarding-curriculum", headers=AUTH)

    assert response.status_code == 200
    assert response.json()["version"] == version
    assert [course["code"] for course in response.json()["courses"]] == [expected_course]


def test_invalid_pdf(client, records):
    headers = {**AUTH, "Content-Type": "application/pdf"}
    assert client.post(URL + "/preview", headers=headers, content=b"invalid").status_code == 422


def test_preview_rejects_an_oversized_pdf(client, records):
    headers = {**AUTH, "Content-Type": "application/pdf"}
    response = client.post(
        URL + "/preview", headers=headers, content=b"x" * (MAX_TRANSCRIPT_BYTES + 1)
    )
    assert response.status_code == 413
