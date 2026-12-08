from app.db.student_repository import StudentRepository


def test_get_student_data_stub_returns_fixed_contract_shape():
    data = StudentRepository.getStudentData("student-123")

    assert data["student_id"] == "student-123"
    assert data["program"] == "BSc Artificial Intelligence"
    assert data["program_code"] == "bsc-ai"
    assert data["curriculum_version"] == "2019"
    assert isinstance(data["courses"], list)
    assert len(data["courses"]) > 0

    first = data["courses"][0]
    assert {"code", "title", "term", "grade", "status"} <= set(first.keys())


def test_get_student_data_stub_echoes_requested_student_id():
    assert StudentRepository.getStudentData("42")["student_id"] == "42"
    assert StudentRepository.getStudentData(99)["student_id"] == "99"
