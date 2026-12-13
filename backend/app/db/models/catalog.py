"""Catalog tables: faculties, majors, curricula and courses.

Loaded from Farha's seed file. Read-only for students.
"""

from datetime import date

from sqlalchemy import CheckConstraint, ForeignKey, ForeignKeyConstraint, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Faculty(Base):
    __tablename__ = "faculties"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150), unique=True)


class Program(Base):
    """A major, for example BSc Computer Science."""

    __tablename__ = "programs"
    __table_args__ = (
        UniqueConstraint("faculty_id", "name"),
        CheckConstraint("total_credits > 0", name="total_credits_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    faculty_id: Mapped[int] = mapped_column(ForeignKey("faculties.id"))
    name: Mapped[str] = mapped_column(String(150))
    total_credits: Mapped[int]


class Curriculum(Base):
    """One version of a program's study plan, for example 2023."""

    __tablename__ = "curricula"
    __table_args__ = (UniqueConstraint("program_id", "version"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    program_id: Mapped[int] = mapped_column(ForeignKey("programs.id"))
    version: Mapped[str] = mapped_column(String(20))
    effective_from: Mapped[date]

    program: Mapped[Program] = relationship()


class Requirement(Base):
    """A requirement group of one curriculum, for example Technical electives (15 credits)."""

    __tablename__ = "requirements"
    __table_args__ = (
        UniqueConstraint("curriculum_id", "name"),
        # Lets curriculum_courses prove a course's group belongs to the same curriculum.
        UniqueConstraint("id", "curriculum_id"),
        CheckConstraint("min_credits >= 0", name="min_credits_not_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    curriculum_id: Mapped[int] = mapped_column(ForeignKey("curricula.id"))
    name: Mapped[str] = mapped_column(String(150))
    min_credits: Mapped[int]


class Course(Base):
    """A course code and title. Credit hours belong to the curriculum that lists the course."""

    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    title: Mapped[str] = mapped_column(String(200))


class CurriculumCourse(Base):
    """A course listed in one curriculum: its credit hours and optionally its requirement group.

    One row per (curriculum, course), so a course counts toward at most one group.
    Credit hours live here because the same course can be worth a different number of hours in
    each curriculum (ENGL 101 is 0 hours in AI 2019 and 3 in CS 2017). A bylaw may list a course
    worth no credit hours, so zero is allowed and negative hours stay out.
    `requirement_id` is empty when the catalog does not say which group the course is in.
    """

    __tablename__ = "curriculum_courses"
    __table_args__ = (
        ForeignKeyConstraint(
            ["requirement_id", "curriculum_id"],
            ["requirements.id", "requirements.curriculum_id"],
        ),
        # Lets course_prerequisites prove a prerequisite belongs to the same curriculum.
        UniqueConstraint("course_id", "curriculum_id"),
        CheckConstraint("credits >= 0", name="credits_not_negative"),
    )

    curriculum_id: Mapped[int] = mapped_column(ForeignKey("curricula.id"), primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), primary_key=True)
    requirement_id: Mapped[int | None]
    credits: Mapped[int]


class CoursePrerequisite(Base):
    """Inside one curriculum, `course_id` needs `prerequisite_id` first.

    The curriculum is part of the key because the same course can need a different prerequisite
    in each curriculum, and a link may never cross curricula. A row disappears with the curriculum
    course it points from, so dropping a course drops its links.
    """

    __tablename__ = "course_prerequisites"
    __table_args__ = (
        ForeignKeyConstraint(
            ["course_id", "curriculum_id"],
            ["curriculum_courses.course_id", "curriculum_courses.curriculum_id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["prerequisite_id", "curriculum_id"],
            ["curriculum_courses.course_id", "curriculum_courses.curriculum_id"],
            ondelete="CASCADE",
        ),
        CheckConstraint("course_id <> prerequisite_id", name="not_its_own"),
    )

    curriculum_id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(primary_key=True)
    prerequisite_id: Mapped[int] = mapped_column(primary_key=True)


class ElectiveGroup(Base):
    """One elective choice of a curriculum, for example "4 credits from these three courses".

    An elective group is not a requirement group: it says which courses may fill a choice, not how
    many credits a whole bucket needs. `required_courses` is empty unless the bylaw counts options
    in courses instead of credits (BI: choose 1, choose 3). `track` names an alternative (CS:
    General, Media Informatics, Big Data) and `subject_area` copies the specification's own label.
    """

    __tablename__ = "elective_groups"
    __table_args__ = (
        UniqueConstraint("curriculum_id", "name"),
        # Lets elective_group_courses prove a link belongs to the group's own curriculum.
        UniqueConstraint("id", "curriculum_id"),
        CheckConstraint("required_credits >= 0", name="required_credits_not_negative"),
        CheckConstraint(
            "required_courses IS NULL OR required_courses > 0", name="required_courses_positive"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    curriculum_id: Mapped[int] = mapped_column(ForeignKey("curricula.id"))
    name: Mapped[str] = mapped_column(String(200))
    required_credits: Mapped[int]
    required_courses: Mapped[int | None]
    track: Mapped[str | None] = mapped_column(String(100))
    subject_area: Mapped[str | None] = mapped_column(String(200))


class ElectiveGroupCourse(Base):
    """A course an elective group accepts, either as a choice or as a compulsory part of it.

    The course must be listed in the same curriculum, and the row disappears with the curriculum
    course or the group it belongs to, so a dropped catalog leaves nothing behind. One course can be
    listed by two groups (the CS tracks share electives), so the key is the group and the course.
    """

    __tablename__ = "elective_group_courses"
    __table_args__ = (
        ForeignKeyConstraint(
            ["elective_group_id", "curriculum_id"],
            ["elective_groups.id", "elective_groups.curriculum_id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["course_id", "curriculum_id"],
            ["curriculum_courses.course_id", "curriculum_courses.curriculum_id"],
            ondelete="CASCADE",
        ),
        CheckConstraint("role IN ('elective', 'compulsory')", name="role_known"),
    )

    elective_group_id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(primary_key=True)
    curriculum_id: Mapped[int]
    role: Mapped[str] = mapped_column(String(10))


class ElectiveGroupPrefix(Base):
    """A course-code prefix an elective accepts, for example any NSCI course.

    The rule is open-ended, so it is stored as the prefix the document states instead of being
    expanded into the courses the catalog happens to list today.
    """

    __tablename__ = "elective_group_prefixes"
    __table_args__ = (CheckConstraint("prefix = upper(prefix)", name="prefix_uppercase"),)

    elective_group_id: Mapped[int] = mapped_column(
        ForeignKey("elective_groups.id", ondelete="CASCADE"), primary_key=True
    )
    prefix: Mapped[str] = mapped_column(String(10), primary_key=True)
