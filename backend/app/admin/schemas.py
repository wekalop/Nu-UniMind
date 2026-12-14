"""Pydantic request and response models for the admin pages."""

from datetime import datetime

from pydantic import BaseModel, Field


# The admin's sign-in form. The username and password come from the server settings.
class AdminLoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=72)


# One student account as the admin list shows it.
class AdminStudent(BaseModel):
    """A student account. Name, ID and record source stay empty until the student adds them."""

    id: int
    email: str
    name: str | None = None
    student_no: str | None = None
    record_source: str | None = None
    created_at: datetime


# The form an admin fills in to add a student.
class NewStudent(BaseModel):
    """A new student account. The email must be a university address."""

    model_config = {"str_strip_whitespace": True}

    email: str = Field(
        max_length=255,
        pattern=r"^[A-Za-z0-9._]+@nu\.edu\.eg$",
        examples=["h.medhat2446@nu.edu.eg"],
    )
    name: str = Field(min_length=2, max_length=150, examples=["Hassan Medhat"])
    student_no: str | None = Field(
        default=None,
        pattern=r"^\d{4,12}$",
        examples=["221002446"],
        description="The university ID number, digits only. Optional.",
    )
    password: str = Field(min_length=8, max_length=72)
