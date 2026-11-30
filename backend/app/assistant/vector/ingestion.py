import logging
import re
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from bidi.algorithm import get_display
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from app.assistant.vector.schemas import DocumentChunk, DocumentMetadata

CHUNK_SIZE = 800
CHUNK_OVERLAP = 120
logger = logging.getLogger(__name__)


def extract_pages(path: Path, header_patterns: list[str] | None = None) -> list[tuple[int, str]]:
    pages = []
    headers = [re.compile(pattern) for pattern in header_patterns or []]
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
            if line == str(number) or any(pattern.search(line) for pattern in headers):
                continue
            lines.append(line)
        cleaned = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
        if not cleaned:
            logger.warning("Skipping page %s: blank or scanned; check the original PDF", number)
            continue
        pages.append((number, cleaned))
    if not pages:
        raise ValueError("The PDF has no readable pages; OCR or another source is needed")
    return pages


def chunk_pages(pages: list[tuple[int, str]], metadata: DocumentMetadata) -> list[DocumentChunk]:
    pattern = (
        re.compile(metadata.section_pattern, re.MULTILINE | re.IGNORECASE)
        if metadata.section_pattern
        else None
    )
    start_pattern = (
        re.compile(metadata.section_start_pattern, re.MULTILINE)
        if metadata.section_start_pattern
        else None
    )
    started = start_pattern is None
    chunks = []
    heading = ""
    section_title = None
    previous_page = None
    for page, text in pages:
        if previous_page is not None and page != previous_page + 1:
            heading = ""
            section_title = None
        sections = []
        start = 0
        search_from = 0
        if not started and (match := start_pattern.search(text)):
            started = True
            search_from = match.end()
        for match in pattern.finditer(text, search_from) if pattern and started else []:
            if match.start() > start:
                sections.append((heading, section_title, text[start : match.start()]))
            heading = match.group().strip()
            section_title = (match.groupdict().get("title") or heading).strip()
            start = match.start()
        sections.append((heading, section_title, text[start:]))
        index = 0
        for title, label, body in sections:
            if not body.strip():
                continue
            if title and body.startswith(title):
                body = body[len(title) :].strip()
            prefix = title + "\n\n" if title else ""
            size = CHUNK_SIZE - len(prefix)
            if size <= 0:
                raise ValueError("Section headings must be shorter than the chunk size")
            splitter = RecursiveCharacterTextSplitter(
                chunk_size=size, chunk_overlap=min(CHUNK_OVERLAP, size - 1)
            )
            for part in splitter.split_text(body) if body else [""]:
                part = (prefix + part).strip()
                identity = f"{metadata.document_id}:{metadata.version}:{page}:{index}:{part}"
                chunks.append(
                    DocumentChunk(
                        **metadata.model_dump(),
                        chunk_id=str(uuid5(NAMESPACE_URL, identity)),
                        page=page,
                        text=part,
                        section_title=label,
                    )
                )
                index += 1
        previous_page = page
    return chunks
