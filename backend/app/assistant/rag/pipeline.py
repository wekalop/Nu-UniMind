"""RAG pipeline logic.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

import logging
import re
from collections.abc import Iterator, Sequence
from functools import lru_cache

from app.assistant.chat.schemas import (
    ChatResponse,
    Check,
    Mode,
    Source,
    StructuredAnswer,
    Suggestion,
)
from app.assistant.rag import llm
from app.assistant.rag.prompt import (
    REWRITE_PROMPT,
    build_card_prompt,
    build_prompt,
    build_rewrite_prompt,
    card_system_prompt,
    system_prompt,
)
from app.assistant.rag.schemas import AnswerCard, StudentContext, Turn
from app.assistant.vector.schemas import SearchResult
from app.assistant.vector.service import VectorStore
from app.core.errors import AppError

logger = logging.getLogger(__name__)

# A student with no saved record (or a program without bylaws yet) gets the AI 2019 bylaws,
# the only ones loaded, and no condition can be shown as met or missing.
DEMO_SCOPE = {"program": "bsc-ai", "curriculum_version": "2019"}
DEMO_STUDENT = "BSc Artificial Intelligence student, 2019 curriculum (no course record yet)"
NO_RECORD = StudentContext(scope=DEMO_SCOPE, description=DEMO_STUDENT, has_record=False)
MAX_CHECKS = 5
MAX_SUGGESTIONS = 3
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
def _search(question: str, mode: Mode, student: StudentContext) -> list[SearchResult]:
    try:
        if mode == "academic":
            return get_vector_store().search("bylaw", question, student.scope, limit=PASSAGE_LIMIT)
        return get_vector_store().search("procedure", question, limit=PASSAGE_LIMIT)
    except Exception as error:
        logger.exception("Vector DB search failed")
        raise AppError(
            "The document search is unavailable. Please try again later.",
            code="search_unavailable",
            status_code=503,
        ) from error


# The question as it reads without the conversation, for the search: "What about its credit
# hours?" becomes "What are the credit hours of AIS 301 Machine Learning?". The first question of
# a chat skips this, and a failed rewrite falls back to the student's own words.
def _standalone(question: str, history: Sequence[Turn]) -> str:
    if not history:
        return question
    try:
        rewritten = llm.generate(REWRITE_PROMPT, build_rewrite_prompt(question, history))
    except Exception:
        logger.warning("Question rewrite failed; using the original question", exc_info=True)
        return question
    lines = rewritten.strip().splitlines()
    return lines[0].strip().strip('"') if lines and lines[0].strip() else question


# Who is asking, for the prompts: Academic mode only, with the record when there is one.
def _about(mode: Mode, student: StudentContext) -> str | None:
    if mode != "academic":
        return None
    if student.record is None:
        return student.description
    return f"{student.description}\n\nAcademic record:\n{student.record}"


# Whether the student's own record can answer when the documents have nothing.
def _has_record_text(mode: Mode, student: StudentContext) -> bool:
    return mode == "academic" and student.record is not None


# The message for the LLM; Academic mode also says who the student is, and a follow-up carries
# the recent conversation and its rewritten form.
def _prompt(
    question: str,
    mode: Mode,
    passages: list[SearchResult],
    student: StudentContext,
    history: Sequence[Turn] = (),
    standalone: str | None = None,
) -> str:
    return build_prompt(question, passages, _about(mode, student), history, standalone)


# A short, readable excerpt for a source card: the PDF's line wraps joined into spaces,
# paragraph breaks kept, and cut at a word with "…".
def _excerpt(text: str) -> str:
    text = LINE_BREAK.sub(" ", text.strip())
    if len(text) <= EXCERPT_LENGTH:
        return text
    cut = text[:EXCERPT_LENGTH].rsplit(maxsplit=1)[0]
    return cut.rstrip(",.;:") + "…"


# The answer when the documents have nothing for the question. Academic answers get a
# "not found" card so the UI shows the verdict; Docs answers stay plain.
def _not_found(mode: Mode) -> ChatResponse:
    structured = StructuredAnswer(verdict="not_found") if mode == "academic" else None
    return ChatResponse(answer=NOT_FOUND[mode], sources=[], structured=structured)


# Ask the LLM, turning any provider failure into a clear 503.
def _ask_llm(mode: Mode, prompt: str) -> str:
    try:
        return llm.generate(system_prompt(mode), prompt)
    except Exception as error:
        logger.exception("LLM call failed")
        raise AppError(
            "The assistant is unavailable right now. Please try again later.",
            code="llm_unavailable",
            status_code=503,
        ) from error


# Keep only the passages the answer cites, renumbered 1, 2, ... in the order they are cited,
# so the numbers in the text match the source cards.
def _cite(text: str, passages: list[SearchResult]) -> tuple[ChatResponse, list[SearchResult]]:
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
            source_url=passages[old - 1].source_url,
        )
        for old in order
    ]
    response = ChatResponse(answer=CITATION.sub(renumber, text).strip(), sources=sources)
    return response, [passages[old - 1] for old in order]


# Turn the LLM's card into the response fields: keep only source numbers that exist, cap the
# lists, and leave Docs answers and non-decisions without a card.
def _apply_card(
    question: str, mode: Mode, response: ChatResponse, card: AnswerCard, knows_record: bool
) -> ChatResponse:
    count = len(response.sources)
    structured = None
    if mode == "academic" and card.verdict != "none":
        checks = [
            Check(
                status=check.status if knows_record else "pending",
                text=check.text.strip(),
                sources=sorted({n for n in check.sources if 1 <= n <= count}),
            )
            for check in card.checks
            if check.text.strip()
        ]
        structured = StructuredAnswer(
            verdict=card.verdict,
            checks=checks[:MAX_CHECKS],
            next_step=(card.next_step or "").strip() or None,
            assumptions=(card.assumptions or "").strip() or None,
        )

    questions: list[str] = []
    for follow_up in card.follow_ups:
        text = follow_up.strip()
        if text and text.casefold() != question.strip().casefold() and text not in questions:
            questions.append(text)
    suggestions = [
        Suggestion(kind="question", label=text, question=text)
        for text in questions[:MAX_SUGGESTIONS]
    ]
    return response.model_copy(update={"structured": structured, "suggestions": suggestions})


# Cite the answer, then ask the LLM for its card and follow-up questions. The card is extra:
# if that call fails, the answer is still returned, just without it. An answer that cites nothing
# gets one only when it can rest on the student's record.
def _finish(
    question: str,
    mode: Mode,
    text: str,
    passages: list[SearchResult],
    student: StudentContext,
) -> ChatResponse:
    response, cited = _cite(text, passages)
    from_record = _has_record_text(mode, student)
    if not cited and not from_record:
        return response
    try:
        card = llm.generate_json(
            card_system_prompt(mode),
            build_card_prompt(question, response.answer, cited, _about(mode, student)),
            AnswerCard,
        )
    except Exception:
        logger.warning("Answer card failed; returning the answer without it", exc_info=True)
        return response
    return _apply_card(question, mode, response, card, student.has_record)


# The whole flow: search the documents for this mode, ask the LLM, return the answer and sources.
# `student` says who is asking in Academic mode; Docs mode ignores it. `history` holds the
# recent messages when the student continues a conversation.
def answer(
    question: str,
    mode: Mode,
    student: StudentContext = NO_RECORD,
    history: Sequence[Turn] = (),
) -> ChatResponse:
    standalone = _standalone(question, history)
    passages = _search(standalone, mode, student)
    if not passages and not _has_record_text(mode, student):
        return _not_found(mode)
    prompt = _prompt(question, mode, passages, student, history, standalone)
    text = _ask_llm(mode, prompt)
    if not text:
        return _not_found(mode)
    return _finish(standalone, mode, text, passages, student)


# The same flow, yielding the answer text as it is written and the full response last.
def stream(
    question: str,
    mode: Mode,
    student: StudentContext = NO_RECORD,
    history: Sequence[Turn] = (),
) -> Iterator[str | ChatResponse]:
    standalone = _standalone(question, history)
    passages = _search(standalone, mode, student)
    if not passages and not _has_record_text(mode, student):
        yield _not_found(mode)
        return
    parts: list[str] = []
    try:
        prompt = _prompt(question, mode, passages, student, history, standalone)
        for text in llm.stream(system_prompt(mode), prompt):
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
    yield _finish(standalone, mode, text, passages, student) if text else _not_found(mode)
