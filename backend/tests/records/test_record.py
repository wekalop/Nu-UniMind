AUTH = {"Authorization": "Bearer mock-STU-001"}

RECORD = {
    "faculty_id": "itcs",
    "program_id": "bsc-cs",
    "curriculum_version": "2023",
    "courses": [{"code": "CSCI 211", "term": "Fall 2025", "status": "passed", "grade": "B+"}],
}


# A saved record comes back marked self-entered.
def test_save_record_marks_it_self_entered(client):
    response = client.put("/me/record", json=RECORD, headers=AUTH)

    assert response.status_code == 200
    assert response.json()["source"] == "self"


# Saving a record needs a token.
def test_save_record_requires_token(client):
    assert client.put("/me/record", json=RECORD).status_code == 401
