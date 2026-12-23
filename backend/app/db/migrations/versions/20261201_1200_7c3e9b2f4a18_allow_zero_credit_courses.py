"""allow zero-credit courses

Revision ID: 7c3e9b2f4a18
Revises: 4b1d2c7e9a10
Create Date: 2026-12-01 12:00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "7c3e9b2f4a18"
down_revision: str | None = "4b1d2c7e9a10"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# The bylaw lists courses worth no credit hours (Intensive English, remedial mathematics). They
# are still real courses a student enrols in, so the catalog has to hold them.
# Names are given without the table prefix: the model's naming convention adds `ck_courses_`.
def upgrade() -> None:
    op.drop_constraint("credits_positive", "courses", type_="check")
    op.create_check_constraint("credits_not_negative", "courses", "credits >= 0")


# Tighten the rule again. Fails while a zero-credit course is stored, which is the point.
def downgrade() -> None:
    op.drop_constraint("credits_not_negative", "courses", type_="check")
    op.create_check_constraint("credits_positive", "courses", "credits > 0")
