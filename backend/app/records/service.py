"""Record logic.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

from app.records.schemas import StudentRecord, StudentRecordIn


# Mock: echo the record back as self-entered. The real version validates and saves it.
def save_record(_student_id: str, record: StudentRecordIn) -> StudentRecord:
    return StudentRecord(**record.model_dump(), source="self")
