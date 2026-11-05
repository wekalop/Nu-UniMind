


# ==========================================
# 1. IMPORTS
# ==========================================

from sqlalchemy import (
    create_engine, Column, Integer, String, Boolean,
    Date, DateTime, ForeignKey, Text, JSON,
    UniqueConstraint, CheckConstraint
)

from sqlalchemy.orm import declarative_base, relationship
from datetime import datetime

#create engine
engine = create_engine(
    "mysql+pymysql://university_user:UniMind2026@localhost/UniversityDB",
    echo=True
)


# ==========================================
# 2. BASE
# ==========================================

Base = declarative_base()


# ==========================================
# 3. PROGRAMS
# ==========================================

class Program(Base):
    __tablename__ = "Programs"

    Program_ID = Column(Integer, primary_key=True, autoincrement=True)
    Name = Column(String(150), nullable=False)
    Total_Credits = Column(Integer, nullable=False)

    curricula = relationship("Curriculum", back_populates="program")


# ==========================================
# 4. CURRICULA
# ==========================================

class Curriculum(Base):
    __tablename__ = "Curricula"

    Curricula_ID = Column(Integer, primary_key=True, autoincrement=True)
    Program_ID = Column(Integer, ForeignKey("Programs.Program_ID"), nullable=False)
    Version = Column(String(20), nullable=False)
    Effective_From = Column(Date, nullable=False)

    program = relationship("Program", back_populates="curricula")
    requirements = relationship("Requirement", back_populates="curriculum")
    students = relationship("Student", back_populates="curriculum")


# ==========================================
# 5. REQUIREMENTS
# ==========================================

class Requirement(Base):
    __tablename__ = "Requirements"

    Requirements_ID = Column(Integer, primary_key=True, autoincrement=True)
    Curricula_ID = Column(Integer, ForeignKey("Curricula.Curricula_ID"), nullable=False)
    Name = Column(String(150), nullable=False)
    Min_Credits = Column(Integer, nullable=False)

    curriculum = relationship("Curriculum", back_populates="requirements")
    courses = relationship("CurriculumCourse", back_populates="requirement")


# ==========================================
# 6. COURSES
# ==========================================

class Course(Base):
    __tablename__ = "Courses"

    Course_ID = Column(Integer, primary_key=True, autoincrement=True)
    Code = Column(String(30), nullable=False, unique=True)
    Title = Column(String(200), nullable=False)
    Credits = Column(Integer, nullable=False)

    curriculum_groups = relationship("CurriculumCourse", back_populates="course")
    enrollments = relationship("Enrollment", back_populates="course")

    prerequisites = relationship(
        "CoursePrerequisite",
        foreign_keys="CoursePrerequisite.Course_ID",
        back_populates="course"
    )

    required_by = relationship(
        "CoursePrerequisite",
        foreign_keys="CoursePrerequisite.Prerequisite_ID",
        back_populates="prerequisite"
    )


# ==========================================
# 7. CURRICULUM_COURSES
# ==========================================

class CurriculumCourse(Base):
    __tablename__ = "Curriculum_courses"

    Requirements_ID = Column(
        Integer,
        ForeignKey("Requirements.Requirements_ID"),
        primary_key=True
    )

    Course_ID = Column(
        Integer,
        ForeignKey("Courses.Course_ID"),
        primary_key=True
    )

    requirement = relationship("Requirement", back_populates="courses")
    course = relationship("Course", back_populates="curriculum_groups")


# ==========================================
# 8. COURSE_PREREQUISITES
# ==========================================

class CoursePrerequisite(Base):
    __tablename__ = "Course_prerequisites"

    Course_ID = Column(
        Integer,
        ForeignKey("Courses.Course_ID"),
        primary_key=True
    )

    Prerequisite_ID = Column(
        Integer,
        ForeignKey("Courses.Course_ID"),
        primary_key=True
    )

    __table_args__ = (
        CheckConstraint(
            "Course_ID <> Prerequisite_ID",
            name="check_course_not_own_prerequisite"
        ),
    )

    course = relationship(
        "Course",
        foreign_keys=[Course_ID],
        back_populates="prerequisites"
    )

    prerequisite = relationship(
        "Course",
        foreign_keys=[Prerequisite_ID],
        back_populates="required_by"
    )


# ==========================================
# 9. STUDENTS
# ==========================================

class Student(Base):
    __tablename__ = "Students"

    Student_ID = Column(String(30), primary_key=True)
    Student_Name = Column(String(150), nullable=False)

    Curricula_ID = Column(
        Integer,
        ForeignKey("Curricula.Curricula_ID"),
        nullable=False
    )

    Is_Synthetic = Column(Boolean, nullable=False, default=False)
    Created_At = Column(DateTime, nullable=False, default=datetime.utcnow)

    curriculum = relationship("Curriculum", back_populates="students")

    credentials = relationship(
        "StudentCredential",
        back_populates="student",
        uselist=False
    )

    enrollments = relationship("Enrollment", back_populates="student")
    conversations = relationship("Conversation", back_populates="student")


# ==========================================
# 10. STUDENT_CREDENTIALS
# ==========================================

class StudentCredential(Base):
    __tablename__ = "Student_Credentials"

    Student_ID = Column(
        String(30),
        ForeignKey("Students.Student_ID"),
        primary_key=True
    )

    Email = Column(String(255), nullable=False, unique=True)
    Password_Hash = Column(String(255), nullable=False)

    student = relationship("Student", back_populates="credentials")


# ==========================================
# 11. ENROLLMENTS
# ==========================================

class Enrollment(Base):
    __tablename__ = "Enrollments"

    Enrollment_ID = Column(Integer, primary_key=True, autoincrement=True)

    Student_ID = Column(
        String(30),
        ForeignKey("Students.Student_ID"),
        nullable=False
    )

    Course_ID = Column(
        Integer,
        ForeignKey("Courses.Course_ID"),
        nullable=False
    )

    Term = Column(String(30), nullable=False)
    Grade = Column(String(10), nullable=True)
    Status = Column(String(20), nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "Student_ID", "Course_ID", "Term",
            name="unique_student_course_term"
        ),

        CheckConstraint(
            "Status IN ('completed', 'in_progress', 'withdrawn')",
            name="check_enrollment_status"
        ),
    )

    student = relationship("Student", back_populates="enrollments")
    course = relationship("Course", back_populates="enrollments")


# ==========================================
# 12. CONVERSATIONS
# ==========================================

class Conversation(Base):
    __tablename__ = "Conversations"

    Conversation_ID = Column(Integer, primary_key=True, autoincrement=True)

    Student_ID = Column(
        String(30),
        ForeignKey("Students.Student_ID"),
        nullable=False
    )

    Mode = Column(String(20), nullable=False)
    Title = Column(String(200))
    Created_At = Column(DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        CheckConstraint(
            "Mode IN ('academic', 'docs')",
            name="check_conversation_mode"
        ),
    )

    student = relationship("Student", back_populates="conversations")

    messages = relationship(
        "Message",
        back_populates="conversation",
        cascade="all, delete-orphan"
    )


# ==========================================
# 13. MESSAGES
# ==========================================

class Message(Base):
    __tablename__ = "Messages"

    Messages_ID = Column(Integer, primary_key=True, autoincrement=True)

    Conversation_ID = Column(
        Integer,
        ForeignKey("Conversations.Conversation_ID", ondelete="CASCADE"),
        nullable=False
    )

    Role = Column(String(20), nullable=False)
    Content = Column(Text, nullable=False)
    Sources = Column(JSON, nullable=True)
    Created_At = Column(DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        CheckConstraint(
            "Role IN ('user', 'assistant')",
            name="check_message_role"
        ),
    )

    conversation = relationship("Conversation", back_populates="messages")


# ==========================================
# 14. DATABASE CONNECTION
# ==========================================

engine = create_engine(
    "mysql+pymysql://university_user:UniMind2026@localhost/UniversityDB",
    echo=True
)


# ==========================================
# 15. CREATE ALL TABLES
# ==========================================

Base.metadata.create_all(engine)

print("All 11 tables created successfully!")
