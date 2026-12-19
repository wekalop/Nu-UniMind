"""elective rules per curriculum

Revision ID: c7e4a19d3b52
Revises: b3f7c21d9e04
Create Date: 2026-12-13 15:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c7e4a19d3b52"
down_revision: str | None = "b3f7c21d9e04"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# The bylaws state elective choices the requirement groups cannot express: "4 credits from these
# three courses", "choose 1", "6 credits plus two compulsory courses", "any NSCI course". They belong
# to one curriculum and may only accept that curriculum's courses.
def upgrade() -> None:
    op.create_table(
        "elective_groups",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("curriculum_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("required_credits", sa.Integer(), nullable=False),
        sa.Column("required_courses", sa.Integer(), nullable=True),
        sa.Column("track", sa.String(length=100), nullable=True),
        sa.Column("subject_area", sa.String(length=200), nullable=True),
        sa.ForeignKeyConstraint(
            ["curriculum_id"],
            ["curricula.id"],
            name=op.f("fk_elective_groups_curriculum_id_curricula"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_elective_groups")),
        sa.UniqueConstraint("curriculum_id", "name", name=op.f("uq_elective_groups_curriculum_id")),
        sa.UniqueConstraint("id", "curriculum_id", name=op.f("uq_elective_groups_id")),
        sa.CheckConstraint(
            "required_credits >= 0",
            name=op.f("ck_elective_groups_required_credits_not_negative"),
        ),
        sa.CheckConstraint(
            "required_courses IS NULL OR required_courses > 0",
            name=op.f("ck_elective_groups_required_courses_positive"),
        ),
    )
    op.create_table(
        "elective_group_courses",
        sa.Column("elective_group_id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.Integer(), nullable=False),
        sa.Column("curriculum_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(length=10), nullable=False),
        sa.ForeignKeyConstraint(
            ["elective_group_id", "curriculum_id"],
            ["elective_groups.id", "elective_groups.curriculum_id"],
            name=op.f("fk_elective_group_courses_elective_group_id_elective_groups"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["course_id", "curriculum_id"],
            ["curriculum_courses.course_id", "curriculum_courses.curriculum_id"],
            name=op.f("fk_elective_group_courses_course_id_curriculum_courses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "elective_group_id", "course_id", name=op.f("pk_elective_group_courses")
        ),
        sa.CheckConstraint(
            "role IN ('elective', 'compulsory')",
            name=op.f("ck_elective_group_courses_role_known"),
        ),
    )
    op.create_table(
        "elective_group_prefixes",
        sa.Column("elective_group_id", sa.Integer(), nullable=False),
        sa.Column("prefix", sa.String(length=10), nullable=False),
        sa.ForeignKeyConstraint(
            ["elective_group_id"],
            ["elective_groups.id"],
            name=op.f("fk_elective_group_prefixes_elective_group_id_elective_groups"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "elective_group_id", "prefix", name=op.f("pk_elective_group_prefixes")
        ),
        sa.CheckConstraint(
            "prefix = upper(prefix)", name=op.f("ck_elective_group_prefixes_prefix_uppercase")
        ),
    )


def downgrade() -> None:
    op.drop_table("elective_group_prefixes")
    op.drop_table("elective_group_courses")
    op.drop_table("elective_groups")
