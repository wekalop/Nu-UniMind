"""Student record reads for the assistant pipeline.

This module owns the student-record contract used by the RAG pipeline.
The stub below unblocks Hassan now; task 8 replaces it with a real DB read.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Literal, TypedDict


class StudentCourseData(TypedDict):
    """One course row in the student's record (DB enrollment contract)."""

    code: str
    title: str
    term: str
    grade: str | None
    status: Literal["completed", "in_progress", "withdrawn"]


class StudentData(TypedDict):
    """Student record contract consumed by the Academic RAG pipeline.

    `curriculum_version` is the version the student follows (not the newest).
    """

    student_id: str
    program: str
    program_code: str
    curriculum_version: str
    courses: list[StudentCourseData]


# Fixed demo record (BSc AI 2019). Task 8 will read the real student from PostgreSQL.
_DEMO_STUDENT_DATA: StudentData = {
    "student_id": "",
    "program": "BSc Artificial Intelligence",
    "program_code": "bsc-ai",
    "curriculum_version": "2019",
    "courses": [
        {
            "code": "CSCI 101",
            "title": "Introduction to Computer Science",
            "term": "Fall 2024",
            "grade": "A-",
            "status": "completed",
        },
        {
            "code": "CSCI 205",
            "title": "Introduction to Software Engineering",
            "term": "Spring 2025",
            "grade": "B+",
            "status": "completed",
        },
        {
            "code": "CSCI 207",
            "title": "Introduction to Data Structures and Algorithms",
            "term": "Fall 2025",
            "grade": "B",
            "status": "completed",
        },
        {
            "code": "AIS 201",
            "title": "Introduction to Artificial Intelligence",
            "term": "Spring 2026",
            "grade": None,
            "status": "in_progress",
        },
    ],
}


class StudentRepository:
    """Reads student academic data.

    Task 7 delivers a fixed-data stub so the pipeline is never blocked.
    Task 8 replaces this with a real PostgreSQL query by student id.
    """

    @staticmethod
    def getStudentData(student_id: str | int) -> StudentData:
        """Return the student's record (stub).

        Name mirrors the story/pipeline contract (`getStudentData`).
        The shape is the contract for the RAG pipeline:
        - student_id: the requested student
        - program / program_code: the student's program
        - curriculum_version: the version the student follows (not the newest)
        - courses: taken courses with term, grade, and status
        """
        data = deepcopy(_DEMO_STUDENT_DATA)
        data["student_id"] = str(student_id)
        return data
