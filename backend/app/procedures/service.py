"""Procedures logic: read the Markdown guides in `data/sources/procedures`. No FastAPI imports.

These are the same files the Docs Assistant answers from, so the pages and the chat agree.
"""

import re
from pathlib import Path

from app.core.errors import NotFoundError
from app.procedures.schemas import Procedure, ProcedureDetail

# repo/data in a source checkout, /data in Docker (mounted by Compose).
GUIDES = Path(__file__).resolve().parents[3] / "data" / "sources" / "procedures"
GUIDE = re.compile(
    r"# (?P<title>[^\n]+)\n+"
    r"\*\*Category\*\* · (?P<category>[^\n]+)\n+"
    r"\*\*Also known as\*\* · (?P<aliases>[^\n]+)\n+"
    r"(?P<content>.+)",
    re.DOTALL,
)


# Read one guide file. The file name is the service's address (slug).
def _read(path: Path) -> ProcedureDetail:
    guide = GUIDE.fullmatch(path.read_text(encoding="utf-8-sig").strip())
    if guide is None:
        raise ValueError(f"{path.name} must start with a title, Category and Also known as")
    return ProcedureDetail(
        slug=path.stem,
        title=guide["title"].strip(),
        category=guide["category"].strip(),
        aliases=[name.strip() for name in guide["aliases"].split(",")],
        content=guide["content"],
    )


# GET /procedures: every service, by title.
def list_procedures() -> list[Procedure]:
    return sorted((_read(path) for path in GUIDES.glob("*.md")), key=lambda item: item.title)


# GET /procedures/{slug}: one guide. The slug is matched against the files, never used as a path.
def get_procedure(slug: str) -> ProcedureDetail:
    for path in GUIDES.glob("*.md"):
        if path.stem == slug:
            return _read(path)
    raise NotFoundError("Procedure not found")
