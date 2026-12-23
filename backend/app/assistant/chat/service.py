"""Chat logic.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

import json
import logging
import re
from collections.abc import Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.assistant.chat.record import record_text
from app.assistant.chat.schemas import (
    ChatRequest,
    ChatResponse,
    Check,
    Mode,
    Source,
    StructuredAnswer,
    Suggestion,
)
from app.assistant.rag import pipeline
from app.assistant.rag.schemas import StudentContext, Turn
from app.audit.service import get_audit
from app.conversations.service import generate_title
from app.core.errors import AppError, NotFoundError
from app.core.logging import request_id_var
from app.db.conversation_repository import ConversationRepository
from app.db.models import Conversation, Student
from app.db.student_repository import StudentCourseData, StudentRepository
from app.planner.service import get_plan

logger = logging.getLogger(__name__)

# How much of the conversation a follow-up sees: about three question and answer pairs.
HISTORY_MESSAGES = 6
OLDER_BYLAWS = {"bsc-ai": "2019", "bsc-bi": "2018", "bsc-cs": "2017"}
FIRST_NEW_COHORT = 25
GRADUATION_CREDIT_QUESTION = re.compile(
    r"(?=.*(?:\bcredits?\b|ساع(?:ة|ات)))"
    r"(?=.*(?:\b(?:to graduate|for graduation|graduation credits?)\b|تخرج))",
    re.IGNORECASE,
)

# Sample answers shown in the API docs (docs/openapi.json). Real answers come from the pipeline.
EXAMPLE_ANSWERS: dict[Mode, ChatResponse] = {
    "academic": ChatResponse(
        answer=(
            "Yes, if you pass MATH 251 this term. Machine Learning needs CSCI 211 [1] and "
            "MATH 251 [1], and your Spring load must stay within the credit limit [2]."
        ),
        sources=[
            Source(
                title="Mock bylaw",
                page=12,
                version="2023",
                excerpt="Mock excerpt from the bylaw.",
                document_id="mock-bylaw-2023",
            ),
            Source(title="Mock curriculum", page=4, version="2023"),
        ],
        structured=StructuredAnswer(
            verdict="conditional",
            checks=[
                Check(status="met", text="CSCI 211 Data Structures passed", sources=[1]),
                Check(status="pending", text="MATH 251 Probability, in progress", sources=[1]),
                Check(status="met", text="Spring load within the credit limit", sources=[2]),
            ],
            next_step="Keep MATH 251 on track, then add Machine Learning at registration.",
            assumptions="Assumes you pass MATH 251 and the Spring schedule holds.",
        ),
        suggestions=[
            Suggestion(
                kind="question",
                label="What if I fail MATH 251?",
                question="What if I fail MATH 251?",
            ),
            Suggestion(
                kind="question",
                label="Do I need it to graduate?",
                question="Is Machine Learning required to graduate?",
            ),
            Suggestion(kind="action", label="Open graduation audit", target="/academics"),
        ],
    ),
    "docs": ChatResponse(
        answer="Mock answer: request the document from the student services office.",
        sources=[Source(title="Mock procedure guide", page=1, version="2023")],
    ),
}


# One course for the prompt, for example "CSCI 211 Data Structures (B+, Fall 2024)".
def _course_line(course: StudentCourseData) -> str:
    result = course["grade"] if course["status"] == "completed" else course["status"]
    return f"{course['code']} {course['title']} ({str(result).replace('_', ' ')}, {course['term']})"


# Who is asking, for Academic mode: their program, curriculum version and courses. A student
# with no saved record (or a program whose bylaws are not loaded yet) gets the default scope.
def student_context(db: Session, student_id: str) -> StudentContext:
    try:
        data = StudentRepository.getStudentData(student_id, session=db)
    except (NotFoundError, ValueError):
        return pipeline.NO_RECORD
    student = db.get(Student, int(student_id))
    is_sample = student is not None and student.record_source == "sample"
    sample = " (Sample record)" if is_sample else ""
    program_code = data["program_code"]
    version = data["curriculum_version"]
    prefix = (student.student_no or "")[:2] if student else ""
    if not is_sample and program_code in OLDER_BYLAWS and len(prefix) == 2 and prefix.isdecimal():
        version = OLDER_BYLAWS[program_code] if int(prefix) < FIRST_NEW_COHORT else "22-23"
    courses = "; ".join(_course_line(course) for course in data["courses"])
    return StudentContext(
        scope={"program": program_code, "curriculum_version": version},
        description=(
            f"{data['program']} student, {version} curriculum{sample}. "
            f"Courses: {courses or 'none entered yet'}"
        ),
        has_record=True,
    )


# A conversation to continue must be the student's own and use the same assistant.
# Checked before answering, so a bad id fails fast instead of mid-stream.
def check_conversation(db: Session, student_id: str, request: ChatRequest) -> None:
    if request.conversation_id is None:
        return
    conversation = db.scalar(
        select(Conversation).where(
            Conversation.id == request.conversation_id,
            Conversation.student_id == int(student_id),
        )
    )
    if conversation is None:
        raise NotFoundError("Conversation not found")
    if conversation.mode != request.mode:
        raise AppError(
            "This conversation belongs to the other assistant. Start a new chat to switch.",
            code="conversation_mode_mismatch",
            status_code=422,
        )


# Save the question and the answer (with its sources) in one transaction, starting a new
# conversation titled from the question when needed. A failed save keeps the answer.
def _save(
    db: Session, student_id: str, request: ChatRequest, response: ChatResponse
) -> ChatResponse:
    try:
        conversation_id = request.conversation_id
        if conversation_id is None:
            conversation = ConversationRepository.create_conversation(
                student_id,
                mode=request.mode,
                title=generate_title(request.question),
                session=db,
            )
            conversation_id = conversation["id"]
        ConversationRepository.add_message(
            student_id, conversation_id, role="user", content=request.question, session=db
        )
        ConversationRepository.add_message(
            student_id,
            conversation_id,
            role="assistant",
            content=response.answer,
            sources=[source.model_dump() for source in response.sources],
            session=db,
        )
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Saving the conversation failed; returning the answer unsaved")
        return response
    return response.model_copy(update={"conversation_id": conversation_id})


# The context for this question, in Academic mode only: who the student is, plus their GPA,
# credits, requirements and plan. Docs mode never reads the record.
def _context(db: Session, student_id: str, request: ChatRequest) -> StudentContext:
    if request.mode != "academic":
        return pipeline.NO_RECORD
    context = student_context(db, student_id)
    if not context.has_record:
        return context
    record = record_text(get_audit(db, student_id), get_plan(db, student_id))
    return context.model_copy(update={"record": record})


def _graduation_credit_answer(
    db: Session, student_id: str, request: ChatRequest
) -> ChatResponse | None:
    # Leave course-specific and hypothetical questions to the usual pipeline.
    question = " ".join(request.question.split())
    if request.mode != "academic" or not GRADUATION_CREDIT_QUESTION.search(question):
        return None
    if not re.search(
        r"\b(?:how many|how much|remaining|credits? left)\b|كام|كم|فاضل|باقي", question, re.I
    ) or re.search(
        r"\b(?:if|drop|withdraw|courses?|electives?|projects?|capstone|internships?)\b"
        r"|لو|مشروع|تدريب|مادة",
        question,
        re.I,
    ):
        return None

    try:
        audit = get_audit(db, student_id)
    except NotFoundError:
        return None

    credits = audit.credits
    remaining = max(credits.required_credits - credits.earned_credits, 0)
    if re.search(r"[\u0600-\u06ff]", question):
        answer = (
            f"لائحة {audit.program} ({audit.curriculum_version}) بتتطلب "
            f"{credits.required_credits} ساعة معتمدة. حسب السجل المحفوظ، خلصت "
            f"{credits.earned_credits} ساعة محسوبة للتخرج، وفاضلك {remaining} ساعة."
        )
        if credits.in_progress_credits:
            answer += f" عندك {credits.in_progress_credits} ساعة قيد الدراسة لسه ما اتحسبتش."
        if audit.record_source == "sample":
            answer += " الحساب ده مبني على سجل تجريبي."
    else:
        answer = (
            f"Your {audit.program} curriculum ({audit.curriculum_version}) requires "
            f"{credits.required_credits} credit hours. Based on the saved record, "
            f"you've earned {credits.earned_credits} toward graduation, with {remaining} remaining."
        )
        if credits.in_progress_credits:
            answer += f" You also have {credits.in_progress_credits} credit hours in progress."
        if audit.record_source == "sample":
            answer += " These figures are based on a sample record."
    return ChatResponse(
        answer=answer,
        sources=[],
        suggestions=[Suggestion(kind="action", label="Open graduation audit", target="/academics")],
    )


# The last messages of the conversation being continued, oldest first. The repository reads
# only the student's own conversation, and `check_conversation` has already checked it.
def _history(db: Session, student_id: str, request: ChatRequest) -> list[Turn]:
    if request.conversation_id is None:
        return []
    conversation = ConversationRepository.get_conversation(
        student_id, request.conversation_id, session=db
    )
    return [
        Turn(role=message["role"], content=message["content"])
        for message in conversation["messages"][-HISTORY_MESSAGES:]
    ]


# Answer one question through the RAG pipeline for the chosen assistant, then save it.
def answer(db: Session, student_id: str, request: ChatRequest) -> ChatResponse:
    if (response := _graduation_credit_answer(db, student_id, request)) is not None:
        return _save(db, student_id, request, response)
    context = _context(db, student_id, request)
    history = _history(db, student_id, request)
    response = pipeline.answer(request.question, request.mode, context, history=history)
    return _save(db, student_id, request, response)


# Stream one answer as server-sent events: `delta` text, then `done` or `error`.
# The chat is saved only once the answer is complete.
def stream(db: Session, student_id: str, request: ChatRequest) -> Iterator[str]:
    # One server-sent event with a JSON body.
    def event(name: str, data: dict) -> str:
        return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

    try:
        if (response := _graduation_credit_answer(db, student_id, request)) is not None:
            yield event("delta", {"text": response.answer})
            yield event("done", _save(db, student_id, request, response).model_dump())
            return
        context = _context(db, student_id, request)
        history = _history(db, student_id, request)
        for item in pipeline.stream(request.question, request.mode, context, history=history):
            if isinstance(item, ChatResponse):
                yield event("done", _save(db, student_id, request, item).model_dump())
            else:
                yield event("delta", {"text": item})
    except AppError as error:
        yield event(
            "error",
            {
                "error": {
                    "code": error.code,
                    "message": error.message,
                    "request_id": request_id_var.get(),
                }
            },
        )
