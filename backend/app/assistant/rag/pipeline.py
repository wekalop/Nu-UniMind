"""RAG pipeline logic.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

import logging
import re
from collections.abc import Iterator
from functools import lru_cache

from app.assistant.chat.schemas import ChatResponse, Mode, Source
from app.assistant.rag import llm
from app.assistant.rag.prompt import build_prompt, system_prompt
from app.assistant.vector.schemas import SearchResult
from app.assistant.vector.service import VectorStore
from app.core.errors import AppError

logger = logging.getLogger(__name__)

# Demo: the student record is skipped, so every student gets the AI 2019 bylaws.
# Later this comes from getStudentData (the student's program and curriculum version).
DEMO_SCOPE = {"program": "bsc-ai", "curriculum_version": "2019"}
DEMO_STUDENT = "BSc Artificial Intelligence student, 2019 curriculum (no course record yet)"
PASSAGE_LIMIT = 6
EXCERPT_LENGTH = 300
CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
LINE_BREAK = re.compile(r"(?<!\n)\n(?!\n)")

NOT_FOUND = {
    "academic": "I couldn't find this in the bylaws I have, so I can't answer it reliably.",
    "docs": "I couldn't find this in the procedure documents I have, so I can't answer it.",
}


# One Vector DB connection per process (it also loads the embedding model).
@lru_cache(maxsize=1)
def get_vector_store() -> VectorStore:
    return VectorStore.from_settings()


# Academic mode searches the bylaws for the student's program; docs mode searches procedures.
def _search(question: str, mode: Mode) -> list[SearchResult]:
    try:
        if mode == "academic":
            return get_vector_store().search("bylaw", question, DEMO_SCOPE, limit=PASSAGE_LIMIT)
        return get_vector_store().search("procedure", question, limit=PASSAGE_LIMIT)
    except Exception as error:
        logger.exception("Vector DB search failed")
        raise AppError(
            "The document search is unavailable. Please try again later.",
            code="search_unavailable",
            status_code=503,
        ) from error


# The message for the LLM; Academic mode also says who the student is.
def _prompt(question: str, mode: Mode, passages: list[SearchResult]) -> str:
    student = DEMO_STUDENT if mode == "academic" else None
    return build_prompt(question, passages, student)


# A short, readable excerpt for a source card: the PDF's line wraps joined into spaces,
# paragraph breaks kept, and cut at a word with "…".
def _excerpt(text: str) -> str:
    text = LINE_BREAK.sub(" ", text.strip())
    if len(text) <= EXCERPT_LENGTH:
        return text
    cut = text[:EXCERPT_LENGTH].rsplit(maxsplit=1)[0]
    return cut.rstrip(",.;:") + "…"


# Ask the LLM, turning any provider failure into a clear 503.
def _ask_llm(question: str, mode: Mode, passages: list[SearchResult]) -> str:
    try:
        return llm.generate(system_prompt(mode), _prompt(question, mode, passages))
    except Exception as error:
        logger.exception("LLM call failed")
        raise AppError(
            "The assistant is unavailable right now. Please try again later.",
            code="llm_unavailable",
            status_code=503,
        ) from error


# Keep only the passages the answer cites, renumbered 1, 2, ... in the order they are cited,
# so the numbers in the text match the source cards.
def _cite(text: str, passages: list[SearchResult]) -> ChatResponse:
    order: list[int] = []
    for group in CITATION.findall(text):
        for number in (int(n) for n in group.split(",")):
            if 1 <= number <= len(passages) and number not in order:
                order.append(number)
    new_number = {old: new for new, old in enumerate(order, start=1)}

    # Rewrite one [..] marker with the new numbers, dropping numbers that match no passage.
    def renumber(match: re.Match[str]) -> str:
        kept = [str(new_number[int(n)]) for n in match.group(1).split(",") if int(n) in new_number]
        return f"[{', '.join(kept)}]" if kept else ""

    sources = [
        Source(
            title=passages[old - 1].title,
            page=passages[old - 1].page,
            version=passages[old - 1].version,
            excerpt=_excerpt(passages[old - 1].text),
            document_id=passages[old - 1].document_id,
        )
        for old in order
    ]
    return ChatResponse(answer=CITATION.sub(renumber, text).strip(), sources=sources)


# The whole flow: search the documents for this mode, ask the LLM, return the answer and sources.
def answer(question: str, mode: Mode) -> ChatResponse:
    passages = _search(question, mode)
    if not passages:
        return ChatResponse(answer=NOT_FOUND[mode], sources=[])
    text = _ask_llm(question, mode, passages)
    if not text:
        return ChatResponse(answer=NOT_FOUND[mode], sources=[])
    return _cite(text, passages)


def stream(question: str, mode: Mode) -> Iterator[str | ChatResponse]:
    passages = _search(question, mode)
    if not passages:
        yield ChatResponse(answer=NOT_FOUND[mode], sources=[])
        return
    parts: list[str] = []
    try:
        for text in llm.stream(system_prompt(mode), _prompt(question, mode, passages)):
            parts.append(text)
            yield text
    except Exception as error:
        logger.exception("LLM stream failed")
        raise AppError(
            "The assistant is unavailable right now. Please try again later.",
            code="llm_unavailable",
            status_code=503,
        ) from error
    text = "".join(parts).strip()
    yield _cite(text, passages) if text else ChatResponse(answer=NOT_FOUND[mode], sources=[])
