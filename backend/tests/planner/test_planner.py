from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.audit.schemas import AuditSource
from app.audit.service import Attempt, CatalogCourse, ElectiveRule
from app.auth.service import create_access_token
from app.core.errors import AppError
from app.db.models import Student, StudentCredential
from app.db.session import get_db
from app.main import create_app
from app.planner.schemas import WhatIfChange
from app.planner.service import build_plan, what_if

TODAY = date(2026, 12, 19)
SOURCE = AuditSource(
    document="BSc Testing bylaws", version="2024", effective_from=date(2024, 9, 1), section=""
)


# The audit inputs for a made-up curriculum of 3-credit courses in one group.
def inputs(codes, *attempts, electives=(), required=None):
    catalog = [CatalogCourse(code, f"Course {code}", 3, "Core") for code in codes]
    credits = required if required is not None else 3 * len(codes)
    return {
        "program": "BSc Testing",
        "total_credits": credits,
        "source": SOURCE,
        "requirements": [("Core", credits)],
        "catalog": catalog,
        "attempts": list(attempts),
        "electives": list(electives),
    }


# Each planned term as (term, [codes]).
def layout(plan):
    return [(t.term, [c.code or c.title for c in t.courses]) for t in plan.terms]


# A course needs its prerequisite in an earlier term.
def test_prerequisites_come_in_earlier_terms():
    prerequisites = {"TST 201": ["TST 101"], "TST 301": ["TST 201"]}

    plan = build_plan(inputs(["TST 101", "TST 201", "TST 301"]), prerequisites, TODAY)

    assert layout(plan) == [
        ("Spring 2027", ["TST 101"]),
        ("Fall 2027", ["TST 201"]),
        ("Spring 2028", ["TST 301"]),
    ]
    assert plan.graduation_term == "Spring 2028"


# A Fall or Spring term holds at most 18 credits.
def test_a_term_holds_at_most_18_credits():
    codes = [f"TST {100 + n}" for n in range(7)]

    plan = build_plan(inputs(codes), {}, TODAY)

    assert [t.credits for t in plan.terms] == [18, 3]
    assert plan.max_credits == 18


# While the GPA is below 2.00 a term holds at most 13 credits.
def test_low_gpa_lowers_the_load():
    codes = ["TST 100", "TST 101", "TST 102", "TST 103", "TST 104", "TST 105"]
    record = inputs(codes, Attempt("TST 100", "Fall 2026", "completed", "D"))

    plan = build_plan(record, {}, TODAY)

    assert plan.max_credits == 13
    assert [t.credits for t in plan.terms] == [12, 3]


# Courses in progress show as the current term and count as done for the next one.
def test_courses_in_progress_are_the_current_term():
    record = inputs(["TST 101", "TST 201"], Attempt("TST 101", "Fall 2026", "in_progress", None))

    plan = build_plan(record, {"TST 201": ["TST 101"]}, TODAY)

    assert [(t.term, t.status) for t in plan.terms] == [
        ("Fall 2026", "current"),
        ("Spring 2027", "planned"),
    ]


# The course heading the longest chain goes first when a term is full.
def test_longest_chain_goes_first():
    codes = [f"TST {100 + n}" for n in range(6)] + ["TST 400", "TST 401"]
    prerequisites = {"TST 401": ["TST 400"]}

    plan = build_plan(inputs(codes), prerequisites, TODAY)

    assert "TST 400" in layout(plan)[0][1]
    assert plan.graduation_term == "Fall 2027"


# An elective choice is filled with eligible courses, plus a block when too few are listed.
def test_elective_choices_are_planned():
    rule = ElectiveRule("Pick", 9, courses=["TST 301", "TST 302"])
    record = inputs(["TST 101", "TST 301", "TST 302"], electives=[rule], required=12)

    plan = build_plan(record, {}, TODAY)

    planned = [c for t in plan.terms for c in t.courses]
    assert [(c.code, c.elective) for c in planned] == [
        ("TST 101", None),
        ("TST 301", "Pick"),
        ("TST 302", "Pick"),
        (None, "Pick"),
    ]
    assert planned[-1].credits == 3


# Adding summers can move graduation earlier; a summer holds at most 6 credits.
def test_added_summer_moves_graduation_earlier():
    codes = [f"TST {100 + n}" for n in range(8)]

    result = what_if(
        inputs(codes), {}, TODAY, [WhatIfChange(kind="add_summer", term="Summer 2027")]
    )

    assert result.baseline.graduation_term == "Fall 2027"
    assert ("Summer 2027", ["TST 106", "TST 107"]) in layout(result.scenario)
    assert result.scenario.graduation_term == "Summer 2027"
    assert result.graduation_change == "earlier"


# Postponing a course pushes it, and what needs it, one term later.
def test_postponing_a_course_delays_what_needs_it():
    prerequisites = {"TST 201": ["TST 101"]}

    result = what_if(
        inputs(["TST 101", "TST 201"]),
        prerequisites,
        TODAY,
        [WhatIfChange(kind="postpone", code="TST 101")],
    )

    assert layout(result.scenario) == [("Fall 2027", ["TST 101"]), ("Spring 2028", ["TST 201"])]
    assert result.graduation_change == "later"


# Dropping a course in progress plans it again later; the saved record is not touched.
def test_dropping_a_course_in_progress_plans_it_again():
    taking = Attempt("TST 101", "Fall 2026", "in_progress", None)
    record = inputs(["TST 101", "TST 201"], taking)

    result = what_if(
        record, {"TST 201": ["TST 101"]}, TODAY, [WhatIfChange(kind="drop", code="TST 101")]
    )

    assert layout(result.scenario) == [("Spring 2027", ["TST 101"]), ("Fall 2027", ["TST 201"])]
    assert result.graduation_change == "later"
    assert record["attempts"] == [taking]


# A change to a course that is not in the plan is refused.
@pytest.mark.parametrize("kind", ["postpone", "drop"])
def test_change_to_an_unknown_course_is_refused(kind):
    with pytest.raises(AppError) as error:
        what_if(inputs(["TST 101"]), {}, TODAY, [WhatIfChange(kind=kind, code="XYZ 999")])
    assert (error.value.status_code, error.value.code) == (422, "not_in_plan")


# A course that can never be placed leaves the graduation term empty.
def test_missing_prerequisite_leaves_graduation_unknown():
    plan = build_plan(inputs(["TST 201"]), {"TST 201": ["TST 101"]}, TODAY)

    assert [c.code for c in plan.unscheduled] == ["TST 201"]
    assert plan.graduation_term is None


# A client on the test database and the headers of a student on the test catalog.
@pytest.fixture
def planner(db, catalog):
    student = Student()
    student.credentials = StudentCredential(email="plan.test0001@nu.edu.eg", password_hash="x")
    db.add(student)
    db.commit()
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token(student.id)}"}
    record = {
        "faculty_id": catalog["faculty"].id,
        "program_id": catalog["program"].id,
        "curriculum_version": "2024",
        "courses": [{"code": "TST 101", "term": "Fall 2026", "status": "in_progress"}],
    }
    client.put("/me/record", json=record, headers=headers)
    return client, headers


# GET /me/plan puts TST 102 after TST 101, which it needs.
def test_plan_endpoint_orders_by_prerequisite(planner):
    client, headers = planner

    body = client.get("/me/plan", headers=headers).json()

    assert body["terms"][0]["status"] == "current"
    assert [c["code"] for c in body["terms"][0]["courses"]] == ["TST 101"]
    assert "TST 102" in [c["code"] for c in body["terms"][1]["courses"]]


# POST /me/plan/what-if returns both plans; an invalid change is a 422.
def test_what_if_endpoint_compares_plans(planner):
    client, headers = planner

    drop = client.post(
        "/me/plan/what-if",
        json={"changes": [{"kind": "drop", "code": "TST 101"}]},
        headers=headers,
    )
    invalid = client.post(
        "/me/plan/what-if", json={"changes": [{"kind": "add_summer"}]}, headers=headers
    )

    assert drop.status_code == 200
    assert drop.json()["graduation_change"] == "later"
    assert invalid.status_code == 422


# The plan needs a token.
def test_plan_needs_a_token(client):
    assert client.get("/me/plan").status_code == 401
