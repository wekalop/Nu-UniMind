"""ORM models.

Import every model module here so Alembic autogenerate sees all tables.
"""

from app.db.base import Base
from app.db.models.catalog import (
    Course,
    CoursePrerequisite,
    Curriculum,
    CurriculumCourse,
    ElectiveGroup,
    ElectiveGroupCourse,
    ElectiveGroupPrefix,
    Faculty,
    Program,
    Requirement,
)
from app.db.models.conversation import Conversation, Message
from app.db.models.student import Enrollment, Student, StudentCredential, TranscriptTerm
from app.db.models.verification import VerificationCode

__all__ = [
    "Base",
    "Conversation",
    "Course",
    "CoursePrerequisite",
    "Curriculum",
    "CurriculumCourse",
    "ElectiveGroup",
    "ElectiveGroupCourse",
    "ElectiveGroupPrefix",
    "Enrollment",
    "Faculty",
    "Message",
    "Program",
    "Requirement",
    "Student",
    "StudentCredential",
    "TranscriptTerm",
    "VerificationCode",
]
