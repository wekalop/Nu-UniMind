from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.audit.schemas import AuditSource
from app.audit.service import UNASSIGNED, Attempt, CatalogCourse, ElectiveRule, build_audit
from app.auth.service import create_access_token
from app.db.models import (
    Course,
    ElectiveGroup,
    ElectiveGroupCourse,
    Student,
    StudentCredential,
)
from app.db.session import get_db
from app.main import create_app

SOURCE = AuditSource(
    document="BSc Testing bylaws", version="2024", effective_from=date(2024, 9, 1), section=""
)
CATALOG = [
    CatalogCourse("TST 101", "Testing I", 3, "Core"),
    CatalogCourse("TST 102", "Testing II", 3, "Core"),
    CatalogCourse("TST 201", "Testing III", 3, "Electives"),
    CatalogCourse("TST 001", "Testing Lab", 0, None),
]


# Runs the audit on the made-up catalog above.
def audit(*attempts):
    return build_audit(
        program="BSc Testing",
        total_credits=9,
        source=SOURCE,
        requirements=[("Core", 6), ("Electives", 3)],
        catalog=CATALOG,
        attempts=list(attempts),
    )


# The audit of one requirement group, by name.
def group(result, name):
    return next(g for g in result.requirements if g.name == name)


# Each group gets complete, in progress or remaining from its credits.
def test_group_status_follows_the_credits():
    result = audit(
        Attempt("TST 101", "Fall 2024", "completed", "A"),
        Attempt("TST 102", "Spring 2025", "completed", "B"),
        Attempt("TST 201", "Fall 2025", "in_progress", None),
    )

    assert group(result, "Core").status == "complete"
    assert group(result, "Core").earned_credits == 6
    assert group(result, "Electives").status == "in_progress"
    assert group(result, "Electives").in_progress_credits == 3
    assert result.credits.earned_credits == 6
    assert result.credits.status == "in_progress"


# An empty record leaves every group remaining and the GPA empty.
def test_empty_record_is_remaining_with_no_gpa():
    result = audit()

    assert {g.status for g in result.requirements} == {"remaining"}
    assert result.gpa.gpa is None
    assert result.gpa.meets_minimum is None


# GPA weighs grade points by credit hours, and P stays out of it.
def test_gpa_is_weighted_and_skips_pass_grades():
    result = audit(
        Attempt("TST 101", "Fall 2024", "completed", "A"),
        Attempt("TST 102", "Fall 2024", "completed", "C"),
        Attempt("TST 201", "Fall 2024", "completed", "P"),
    )

    assert result.gpa.gpa == 3.0
    assert result.gpa.graded_credits == 6
    assert result.gpa.meets_minimum is True
    assert group(result, "Electives").earned_credits == 3


def test_a_plus_counts_in_the_gpa_at_four_grade_points():
    result = audit(
        Attempt("TST 101", "Fall 2024", "completed", "A+"),
        Attempt("TST 102", "Fall 2024", "completed", "C"),
    )

    assert result.gpa.gpa == 3.0
    assert result.gpa.graded_credits == 6


# An F earns no credits but counts in the GPA, also while its retake is in progress.
def test_failed_course_counts_in_gpa_until_retaken():
    failed = Attempt("TST 101", "Fall 2024", "completed", "F")
    passed = Attempt("TST 102", "Fall 2024", "completed", "C")

    result = audit(failed, passed, Attempt("TST 101", "Spring 2025", "in_progress", None))

    assert result.gpa.gpa == 1.0
    assert result.gpa.meets_minimum is False
    assert group(result, "Core").earned_credits == 3
    assert group(result, "Core").courses[0].state == "in_progress"


# When a course is repeated, only the latest attempt counts.
def test_only_the_latest_attempt_counts():
    result = audit(
        Attempt("TST 101", "Spring 2025", "completed", "B"),
        Attempt("TST 101", "Fall 2024", "completed", "F"),
    )

    course = group(result, "Core").courses[0]
    assert (course.state, course.grade, course.term) == ("passed", "B", "Spring 2025")
    assert result.gpa.gpa == 3.0


# A taken course with no group shows as unresolved instead of being dropped.
def test_course_without_a_group_is_unresolved():
    result = audit(Attempt("TST 001", "Fall 2024", "completed", "P"))

    loose = group(result, UNASSIGNED)
    assert loose.status == "unresolved"
    assert [c.code for c in loose.courses] == ["TST 001"]


# Every result names the bylaw version it comes from.
def test_results_carry_their_source():
    result = audit()

    assert group(result, "Core").source.section == "Requirement groups"
    assert result.credits.source.section == "Graduation credits"
    assert result.gpa.source.section == "Grades and GPA"
    assert result.gpa.source.version == "2024"


# A client on the test database, a new student and their auth headers.
@pytest.fixture
def account(db):
    student = Student()
    student.credentials = StudentCredential(email="audit.test0001@nu.edu.eg", password_hash="x")
    db.add(student)
    db.commit()
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    headers = {"Authorization": f"Bearer {create_access_token(student.id)}"}
    return TestClient(app), headers


# The endpoint audits the record saved through PUT /me/record.
def test_audit_endpoint_reads_the_saved_record(account, catalog):
    client, headers = account
    record = {
        "faculty_id": catalog["faculty"].id,
        "program_id": catalog["program"].id,
        "curriculum_version": "2024",
        "courses": [{"code": "TST 101", "term": "Fall 2024", "status": "completed", "grade": "B+"}],
    }
    client.put("/me/record", json=record, headers=headers)

    response = client.get("/me/audit", headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body["program"] == "BSc Testing"
    assert body["requirements"][0]["name"] == "Core"
    assert body["requirements"][0]["earned_credits"] == 3
    assert body["gpa"]["gpa"] == 3.3


# A student who skipped onboarding has nothing to audit.
def test_audit_without_a_record_is_not_found(account):
    client, headers = account

    assert client.get("/me/audit", headers=headers).status_code == 404


# The audit needs a valid token.
def test_audit_needs_a_token(client):
    assert client.get("/me/audit").status_code == 401


# A general-education group of 2-credit humanities and social science courses, plus two tracks.
ELECTIVE_CATALOG = [
    CatalogCourse("HUMA 101", "Humanities I", 2, "General"),
    CatalogCourse("HUMA 102", "Humanities II", 2, "General"),
    CatalogCourse("HUMA 103", "Humanities III", 2, "General"),
    CatalogCourse("ENGL 101", "English", 3, "General"),
    CatalogCourse("CSCI 401", "Track A elective", 3, "Major"),
    CatalogCourse("CSCI 402", "Track B elective", 3, "Major"),
    CatalogCourse("CSCI 451", "Track B compulsory", 3, "Major"),
]


# Runs the audit on the elective catalog with the given rules.
def elective_audit(rules, *attempts):
    return build_audit(
        program="BSc Testing",
        total_credits=13,
        source=SOURCE,
        requirements=[("General", 7), ("Major", 6)],
        catalog=ELECTIVE_CATALOG,
        attempts=list(attempts),
        electives=rules,
    )


# A completed course with grade A in Fall 2024.
def passed(code):
    return Attempt(code, "Fall 2024", "completed", "A")


HUMANITIES = ElectiveRule("Humanities", 4, courses=["HUMA 101", "HUMA 102", "HUMA 103"])


# An elective beyond what its choice needs shows as extra: no credits, but still in the GPA.
def test_extra_elective_does_not_count_toward_credits():
    result = elective_audit(
        [HUMANITIES], passed("HUMA 101"), passed("HUMA 102"), passed("HUMA 103")
    )

    general = group(result, "General")
    assert general.earned_credits == 4
    assert [c.counted for c in general.courses[:3]] == [True, True, False]
    assert general.electives[0].status == "complete"
    assert result.credits.earned_credits == 4
    assert result.gpa.graded_credits == 6


# The group is not complete while one of its elective choices is still open.
def test_group_waits_for_its_elective_choices():
    rule = ElectiveRule("Humanities", 4, courses=["HUMA 101", "HUMA 102", "HUMA 103"])
    result = elective_audit([rule], passed("ENGL 101"), passed("HUMA 101"))

    general = group(result, "General")
    assert general.status == "in_progress"
    assert general.electives[0].status == "in_progress"
    assert general.electives[0].earned_credits == 2


# "Choose 1" counts courses, not credits.
def test_choose_n_counts_courses():
    rule = ElectiveRule("Pick one", 2, required_courses=1, courses=["HUMA 101", "HUMA 102"])

    result = elective_audit([rule], passed("HUMA 101"), passed("HUMA 102"))

    choice = group(result, "General").electives[0]
    assert (choice.status, choice.earned_courses, choice.earned_credits) == ("complete", 1, 2)


# A course listed by two choices fills the first one with room.
def test_shared_course_fills_the_first_choice_with_room():
    first = ElectiveRule("First", 2, courses=["HUMA 101", "HUMA 102"])
    second = ElectiveRule("Second", 2, courses=["HUMA 102", "HUMA 103"])

    result = elective_audit([first, second], passed("HUMA 101"), passed("HUMA 102"))

    courses = {c.code: c for c in group(result, "General").courses}
    assert (courses["HUMA 101"].elective, courses["HUMA 102"].elective) == ("First", "Second")
    assert [e.status for e in group(result, "General").electives] == ["complete", "complete"]


# A prefix rule accepts any course with that prefix.
def test_prefix_rule_accepts_matching_courses():
    rule = ElectiveRule("Any humanities", 2, prefixes=["HUMA"])

    result = elective_audit([rule], passed("HUMA 103"))

    assert group(result, "General").electives[0].status == "complete"


# The track with the most progress counts, with its compulsory course; the other track is extra.
def test_track_with_most_progress_counts():
    track_a = ElectiveRule("Track A", 3, track="A", courses=["CSCI 401"])
    track_b = ElectiveRule("Track B", 3, track="B", courses=["CSCI 402"], compulsory=["CSCI 451"])

    result = elective_audit(
        [track_a, track_b], passed("CSCI 401"), passed("CSCI 402"), passed("CSCI 451")
    )

    major = group(result, "Major")
    assert [(e.name, e.status) for e in major.electives] == [("Track B", "complete")]
    assert major.earned_credits == 6
    assert major.status == "complete"
    assert {c.code: c.counted for c in major.courses}["CSCI 401"] is False


# A track is not complete until its compulsory courses are passed.
def test_track_needs_its_compulsory_courses():
    rule = ElectiveRule("Track B", 3, track="B", courses=["CSCI 402"], compulsory=["CSCI 451"])

    result = elective_audit([rule], passed("CSCI 402"))

    assert group(result, "Major").electives[0].status == "in_progress"


# The endpoint reads the elective choices stored for the curriculum.
def test_audit_endpoint_reads_the_elective_choices(account, catalog, db):
    client, headers = account
    choice = ElectiveGroup(curriculum_id=catalog["curriculum"].id, name="Pick", required_credits=3)
    db.add(choice)
    db.flush()
    tst102 = db.scalar(select(Course).where(Course.code == "TST 102"))
    db.add(
        ElectiveGroupCourse(
            elective_group_id=choice.id,
            course_id=tst102.id,
            curriculum_id=catalog["curriculum"].id,
            role="elective",
        )
    )
    db.commit()
    record = {
        "faculty_id": catalog["faculty"].id,
        "program_id": catalog["program"].id,
        "curriculum_version": "2024",
        "courses": [{"code": "TST 102", "term": "Fall 2024", "status": "completed", "grade": "A"}],
    }
    client.put("/me/record", json=record, headers=headers)

    body = client.get("/me/audit", headers=headers).json()

    [core] = [g for g in body["requirements"] if g["name"] == "Core"]
    assert [(e["name"], e["status"]) for e in core["electives"]] == [("Pick", "complete")]
    assert core["electives"][0]["source"]["section"] == "Elective choices"
