"""Store term summaries and lecture details from confirmed transcripts."""

import sqlalchemy as sa
from alembic import op

revision = "a71c3e0592bd"
down_revision = "c7e4a19d3b52"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "transcript_terms",
        sa.Column(
            "student_id",
            sa.Integer,
            sa.ForeignKey("students.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("term", sa.String(30), primary_key=True),
        sa.Column("attempted_credits", sa.Float, nullable=False),
        sa.Column("earned_credits", sa.Float, nullable=False),
        sa.Column("term_gpa", sa.Float, nullable=False),
        sa.Column("overall_gpa", sa.Float, nullable=False),
    )
    op.add_column("enrollments", sa.Column("reported_credits", sa.Float))


def downgrade() -> None:
    op.drop_column("enrollments", "reported_credits")
    op.drop_table("transcript_terms")
