import re
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from bidi.algorithm import get_display
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from app.assistant.vector.schemas import DocumentChunk, DocumentMetadata

CHUNK_SIZE = 800
CHUNK_OVERLAP = 120


def extract_pages(path: Path) -> list[tuple[int, str]]:
    pages = []
    for number, page in enumerate(PdfReader(path).pages, start=1):
        text = page.extract_text() or ""
        arabic = len(re.findall(r"[\u0600-\u06ff]", text))
        latin = len(re.findall(r"[A-Za-z]", text))
        if arabic > latin:
            visual = page.extract_text(extraction_mode="layout") or ""
            text = "\n".join(
                get_display(line, base_dir="R") if re.search(r"[\u0600-\u06ff]", line) else line
                for line in visual.splitlines()
            )
        lines = []
        for line in text.splitlines():
            line = " ".join(line.split())
            if line == str(number) or line.startswith("برنامج الذكاء"):
                continue
            lines.append(line)
        cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
        if not cleaned:
            raise ValueError(f"Page {number} has no selectable text; OCR/manual review is needed")
        pages.append((number, cleaned))
    return pages


def chunk_pages(pages: list[tuple[int, str]], metadata: DocumentMetadata) -> list[DocumentChunk]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
    chunks = []
    for page, text in pages:
        for index, part in enumerate(splitter.split_text(text)):
            identity = f"{metadata.document_id}:{metadata.version}:{page}:{index}:{part}"
            chunks.append(
                DocumentChunk(
                    **metadata.model_dump(),
                    chunk_id=str(uuid5(NAMESPACE_URL, identity)),
                    page=page,
                    text=part,
                )
            )
    return chunks
