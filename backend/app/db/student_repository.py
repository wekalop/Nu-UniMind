"""Student record reads for the assistant pipeline.

This module owns the student-record contract used by the RAG pipeline.
The stub below unblocks Hassan now; task 8 replaces it with a real DB read.
"""

from __future__ import annotations

# Fixed demo record (BSc AI 2019). Task 8 will read the real student from PostgreSQL.
_DEMO_STUDENT_DATA = {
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
    def getStudentData(student_id: str) -> dict:
        """Return the student's record (stub).

        The shape is the contract for the RAG pipeline:
        - student_id: the requested student
        - program / program_code: the student's program
        - curriculum_version: the version the student follows (not the newest)
        - courses: taken courses with term, grade, and status
        """
        return {"student_id": str(student_id), **_DEMO_STUDENT_DATA}
