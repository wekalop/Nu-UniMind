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
        "elective_groups",
        "elective_group_courses",
        "elective_group_prefixes",
        "students",
        "student_credentials",
        "enrollments",
        "transcript_terms",
        "conversations",
        "messages",
        "verification_codes",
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


# The bylaw lists zero-credit courses, so the catalog must accept them; negative hours stay out.
# Hours sit on the curriculum row, because the same course can differ between curricula.
def test_a_course_may_carry_no_credit_hours() -> None:
    checks = {
        str(c.sqltext) for c in TABLES["curriculum_courses"].constraints if hasattr(c, "sqltext")
    }
    assert "credits >= 0" in checks


# The shared course row holds the code and title only, so hours have one source of truth.
def test_a_course_row_holds_no_credit_hours() -> None:
    assert "credits" not in TABLES["courses"].c


def test_a_prerequisite_belongs_to_one_curriculum() -> None:
    primary_key = {c.name for c in TABLES["course_prerequisites"].primary_key.columns}
    assert primary_key == {"curriculum_id", "course_id", "prerequisite_id"}


# One course may be listed by two elective groups (the CS tracks share electives), so the key is
# the group and the course, not the course alone.
def test_an_elective_choice_names_a_course_once_per_group() -> None:
    primary_key = {c.name for c in TABLES["elective_group_courses"].primary_key.columns}
    assert primary_key == {"elective_group_id", "course_id"}


def test_an_elective_link_points_at_a_group_and_a_curriculum_course() -> None:
    targets = {
        element.target_fullname.split(".")[0]
        for constraint in TABLES["elective_group_courses"].foreign_key_constraints
        for element in constraint.elements
    }
    assert targets == {"elective_groups", "curriculum_courses"}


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


# Only one pending code per email, stored as a hash, with a try counter starting at 0.
def test_verification_codes_keep_one_hashed_code_per_email() -> None:
    codes = TABLES["verification_codes"].c
    assert codes.email.unique
    assert "code" not in codes
    assert not codes.code_hash.nullable
    assert not codes.expires_at.nullable
    assert codes.tries.server_default.arg == "0"
