"""The schema matches the design: tables, keys and the rules other modules rely on.

These tests read the model definitions, so they need no running database.
"""

from app.db.models import Base

TABLES = Base.metadata.tables


def test_all_tables_exist() -> None:
    assert set(TABLES) == {
        "faculties",
        "programs",
        "curricula",
        "requirements",
        "courses",
        "curriculum_courses",
        "course_prerequisites",
        "students",
        "student_credentials",
        "enrollments",
        "conversations",
        "messages",
    }


def test_login_details_live_apart_from_the_student() -> None:
    students = TABLES["students"].c
    assert "email" not in students
    assert "password_hash" not in students
    credentials = TABLES["student_credentials"].c
    assert credentials.email.unique
    assert not credentials.password_hash.nullable


def test_record_fields_are_empty_until_onboarding() -> None:
    students = TABLES["students"].c
    assert students.name.nullable
    assert students.curriculum_id.nullable
    assert students.record_source.nullable
    assert students.student_no.nullable
    assert students.student_no.unique


def test_a_course_counts_once_per_curriculum() -> None:
    primary_key = {c.name for c in TABLES["curriculum_courses"].primary_key.columns}
    assert primary_key == {"curriculum_id", "course_id"}


def test_a_student_cannot_repeat_a_course_in_the_same_term() -> None:
    unique_sets = [
        {c.name for c in constraint.columns}
        for constraint in TABLES["enrollments"].constraints
        if constraint.__class__.__name__ == "UniqueConstraint"
    ]
    assert {"student_id", "course_id", "term"} in unique_sets


def test_deleting_a_student_or_chat_removes_what_belongs_to_it() -> None:
    def on_delete(table: str, column: str) -> str | None:
        foreign_key = next(iter(TABLES[table].c[column].foreign_keys))
        return foreign_key.ondelete

    assert on_delete("student_credentials", "student_id") == "CASCADE"
    assert on_delete("enrollments", "student_id") == "CASCADE"
    assert on_delete("conversations", "student_id") == "CASCADE"
    assert on_delete("messages", "conversation_id") == "CASCADE"


def test_chat_history_is_indexed_for_newest_first() -> None:
    index_names = {index.name for index in TABLES["conversations"].indexes}
    assert "ix_conversations_student_id_created_at" in index_names


def test_conversation_modes_match_the_chat_modes() -> None:
    checks = {str(c.sqltext) for c in TABLES["conversations"].constraints if hasattr(c, "sqltext")}
    assert any("academic" in text and "docs" in text and "auto" in text for text in checks)
