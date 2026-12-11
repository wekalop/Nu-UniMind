from app.db.student_repository import StudentCourseData, StudentData, StudentRepository


def test_get_student_data_stub_returns_fixed_contract_shape() -> None:
    data: StudentData = StudentRepository.getStudentData("student-123")

    assert data["student_id"] == "student-123"
    assert data["program"] == "BSc Artificial Intelligence"
    assert data["program_code"] == "bsc-ai"
    assert data["curriculum_version"] == "2019"
    assert isinstance(data["courses"], list)
    assert len(data["courses"]) == 4

    first: StudentCourseData = data["courses"][0]
    assert set(first.keys()) == {"code", "title", "term", "grade", "status"}


def test_get_student_data_stub_echoes_requested_student_id() -> None:
    assert StudentRepository.getStudentData("42")["student_id"] == "42"
    assert StudentRepository.getStudentData("99")["student_id"] == "99"


def test_get_student_data_stub_contains_expected_course_statuses() -> None:
    data = StudentRepository.getStudentData("demo-1")
    by_code = {course["code"]: course for course in data["courses"]}

    in_progress = by_code["AIS 201"]
    assert in_progress["status"] == "in_progress"
    assert in_progress["grade"] is None
    assert in_progress["term"] == "Spring 2026"

    completed = by_code["CSCI 207"]
    assert completed["status"] == "completed"
    assert completed["grade"] == "B"
    assert completed["term"] == "Fall 2025"


def test_get_student_data_stub_returns_a_fresh_copy() -> None:
    first = StudentRepository.getStudentData("demo-1")
    first["courses"][0]["grade"] = "F"
    first["courses"].append(
        {
            "code": "FAKE 999",
            "title": "Injected",
            "term": "Fall 2099",
            "grade": "A",
            "status": "completed",
        }
    )

    second = StudentRepository.getStudentData("demo-1")

    assert second["courses"][0]["grade"] == "A-"
    assert [course["code"] for course in second["courses"]] == [
        "CSCI 101",
        "CSCI 205",
        "CSCI 207",
        "AIS 201",
    ]
