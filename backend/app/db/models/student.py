"""Student accounts and their self-entered academic record."""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.models.catalog import Course, Curriculum


class Student(Base):
    """Created at registration. The record fields stay empty until onboarding.

    `student_no` is the optional university number (not asked at registration).
    `record_source` is `self` or `sample`; empty means the student skipped onboarding.
    """

    __tablename__ = "students"
    __table_args__ = (
        CheckConstraint("record_source IN ('self', 'sample')", name="record_source_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_no: Mapped[str | None] = mapped_column(String(30), unique=True)
    name: Mapped[str | None] = mapped_column(String(150))
    curriculum_id: Mapped[int | None] = mapped_column(ForeignKey("curricula.id"))
    record_source: Mapped[str | None] = mapped_column(String(10))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    curriculum: Mapped[Curriculum | None] = relationship()
    credentials: Mapped["StudentCredential | None"] = relationship(
        back_populates="student", passive_deletes=True
    )
    enrollments: Mapped[list["Enrollment"]] = relationship(
        back_populates="student", passive_deletes=True
    )


class StudentCredential(Base):
    """Login details, kept apart so `getStudentData` never reads the password hash."""

    __tablename__ = "student_credentials"

    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), primary_key=True
    )
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))

    student: Mapped[Student] = relationship(back_populates="credentials")


class Enrollment(Base):
    """One course a student took or is taking."""

    __tablename__ = "enrollments"
    __table_args__ = (
        UniqueConstraint("student_id", "course_id", "term"),
        CheckConstraint("status IN ('completed', 'in_progress', 'withdrawn')", name="status_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"))
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    term: Mapped[str] = mapped_column(String(30))
    grade: Mapped[str | None] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(20))
    reported_credits: Mapped[float | None]

    student: Mapped[Student] = relationship(back_populates="enrollments")
    course: Mapped[Course] = relationship()


class TranscriptTerm(Base):
    """University totals as printed, including the cumulative GPA at the end of this term."""

    __tablename__ = "transcript_terms"

    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), primary_key=True
    )
    term: Mapped[str] = mapped_column(String(30), primary_key=True)
    attempted_credits: Mapped[float]
    earned_credits: Mapped[float]
    term_gpa: Mapped[float]
    overall_gpa: Mapped[float]
