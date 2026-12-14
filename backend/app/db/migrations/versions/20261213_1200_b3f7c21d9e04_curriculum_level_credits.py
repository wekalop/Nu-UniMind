"""curriculum-level credits and prerequisites

Revision ID: b3f7c21d9e04
Revises: 7c3e9b2f4a18
Create Date: 2026-12-13 12:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b3f7c21d9e04"
down_revision: str | None = "7c3e9b2f4a18"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Credit hours move from the shared course to the curriculum that lists it: ENGL 101 is 0 hours in
# AI 2019 and 3 in CS 2017, and one shared value cannot hold both. Existing rows (AI 2019) keep
# their hours, because they are copied across before the old column goes.
def upgrade() -> None:
    op.add_column("curriculum_courses", sa.Column("credits", sa.Integer(), nullable=True))
    op.execute(
        """
        UPDATE curriculum_courses AS cc
        SET credits = c.credits
        FROM courses AS c
        WHERE c.id = cc.course_id
        """
    )
    op.alter_column("curriculum_courses", "credits", existing_type=sa.Integer(), nullable=False)
    op.create_check_constraint("credits_not_negative", "curriculum_courses", "credits >= 0")

    # Lets course_prerequisites point at a (course, curriculum) pair.
    op.create_unique_constraint(
        op.f("uq_curriculum_courses_course_id"),
        "curriculum_courses",
        ["course_id", "curriculum_id"],
    )

    # A prerequisite link belongs to the curriculum that lists both of its courses. When a course
    # sits in more than one curriculum, the earliest one keeps the link; a link that crosses
    # curricula is dropped rather than guessed.
    op.add_column("course_prerequisites", sa.Column("curriculum_id", sa.Integer(), nullable=True))
    op.execute(
        """
        UPDATE course_prerequisites AS cp
        SET curriculum_id = (
            SELECT min(cc.curriculum_id)
            FROM curriculum_courses AS cc
            JOIN curriculum_courses AS pc
              ON pc.curriculum_id = cc.curriculum_id
             AND pc.course_id = cp.prerequisite_id
            WHERE cc.course_id = cp.course_id
        )
        """
    )
    op.execute("DELETE FROM course_prerequisites WHERE curriculum_id IS NULL")
    op.alter_column(
        "course_prerequisites", "curriculum_id", existing_type=sa.Integer(), nullable=False
    )

    op.drop_constraint(op.f("pk_course_prerequisites"), "course_prerequisites", type_="primary")
    op.drop_constraint(
        op.f("fk_course_prerequisites_course_id_courses"),
        "course_prerequisites",
        type_="foreignkey",
    )
    op.drop_constraint(
        op.f("fk_course_prerequisites_prerequisite_id_courses"),
        "course_prerequisites",
        type_="foreignkey",
    )
    op.create_primary_key(
        op.f("pk_course_prerequisites"),
        "course_prerequisites",
        ["curriculum_id", "course_id", "prerequisite_id"],
    )
    op.create_foreign_key(
        op.f("fk_course_prerequisites_course_id_curriculum_courses"),
        "course_prerequisites",
        "curriculum_courses",
        ["course_id", "curriculum_id"],
        ["course_id", "curriculum_id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        op.f("fk_course_prerequisites_prerequisite_id_curriculum_courses"),
        "course_prerequisites",
        "curriculum_courses",
        ["prerequisite_id", "curriculum_id"],
        ["course_id", "curriculum_id"],
        ondelete="CASCADE",
    )

    # `courses` keeps the code and title only, so the hours have one source of truth.
    op.drop_constraint(op.f("ck_courses_credits_not_negative"), "courses", type_="check")
    op.drop_column("courses", "credits")


# The shared column comes back. The earliest curriculum's hours win, and a course that no
# curriculum lists (and so has no hours to copy) is stored as zero.
def downgrade() -> None:
    op.add_column("courses", sa.Column("credits", sa.Integer(), nullable=True))
    op.execute(
        """
        UPDATE courses AS c
        SET credits = earliest.credits
        FROM (
            SELECT DISTINCT ON (course_id) course_id, credits
            FROM curriculum_courses
            ORDER BY course_id, curriculum_id
        ) AS earliest
        WHERE earliest.course_id = c.id
        """
    )
    op.execute("UPDATE courses SET credits = 0 WHERE credits IS NULL")
    op.alter_column("courses", "credits", existing_type=sa.Integer(), nullable=False)
    op.create_check_constraint("credits_not_negative", "courses", "credits >= 0")

    # A prerequisite pair stored for more than one curriculum keeps one row.
    op.drop_constraint(
        op.f("fk_course_prerequisites_course_id_curriculum_courses"),
        "course_prerequisites",
        type_="foreignkey",
    )
    op.drop_constraint(
        op.f("fk_course_prerequisites_prerequisite_id_curriculum_courses"),
        "course_prerequisites",
        type_="foreignkey",
    )
    op.drop_constraint(op.f("pk_course_prerequisites"), "course_prerequisites", type_="primary")
    op.execute(
        """
        DELETE FROM course_prerequisites AS cp
        USING course_prerequisites AS other
        WHERE cp.course_id = other.course_id
          AND cp.prerequisite_id = other.prerequisite_id
          AND cp.curriculum_id > other.curriculum_id
        """
    )
    op.drop_column("course_prerequisites", "curriculum_id")
    op.create_primary_key(
        op.f("pk_course_prerequisites"),
        "course_prerequisites",
        ["course_id", "prerequisite_id"],
    )
    op.create_foreign_key(
        op.f("fk_course_prerequisites_course_id_courses"),
        "course_prerequisites",
        "courses",
        ["course_id"],
        ["id"],
    )
    op.create_foreign_key(
        op.f("fk_course_prerequisites_prerequisite_id_courses"),
        "course_prerequisites",
        "courses",
        ["prerequisite_id"],
        ["id"],
    )

    op.drop_constraint(
        op.f("uq_curriculum_courses_course_id"), "curriculum_courses", type_="unique"
    )
    op.drop_constraint(
        op.f("ck_curriculum_courses_credits_not_negative"),
        "curriculum_courses",
        type_="check",
    )
    op.drop_column("curriculum_courses", "credits")
