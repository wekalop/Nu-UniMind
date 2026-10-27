"""ORM models.

Import every model module here so Alembic autogenerate sees all tables, for example:

    from app.db.models.student import Student  # noqa: F401
"""

from app.db.base import Base

__all__ = ["Base"]
