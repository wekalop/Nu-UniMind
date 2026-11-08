"""Record logic.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

from app.records.schemas import StudentRecord, StudentRecordIn


def save_record(_student_id: str, record: StudentRecordIn) -> StudentRecord:
    """Mock: echoes the record back. The real version validates it and saves it."""
    return StudentRecord(**record.model_dump(), source="self")
