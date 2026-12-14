"""Chat logic.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

import json
from collections.abc import Iterator

from sqlalchemy.orm import Session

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
from app.conversations.service import title_from_question
from app.core.errors import AppError
from app.core.logging import request_id_var
from app.db.conversation_repository import ConversationDetailData, ConversationRepository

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
            Suggestion(kind="action", label="Open graduation audit", target="/academics/audit"),
        ],
    ),
    "docs": ChatResponse(
        answer="Mock answer: request the document from the student services office.",
        sources=[Source(title="Mock procedure guide", page=1, version="2023")],
    ),
}


# Load the saved conversation a request continues, enforcing ownership and mode before the
# pipeline runs. Returns None when the request starts a new conversation.
def resolve_conversation(
    request: ChatRequest,
    student_id: str,
    db: Session,
) -> ConversationDetailData | None:
    if request.conversation_id is None:
        return None
    conversation = ConversationRepository.get_conversation(
        student_id,
        request.conversation_id,
        session=db,
    )
    if conversation["mode"] != request.mode:
        raise AppError(
            "Conversation mode does not match the selected assistant.",
            code="conversation_mode_mismatch",
            status_code=409,
        )
    return conversation


# Save one completed question and answer, creating the conversation on the first turn or
# appending to the requested saved conversation. Ownership comes from the token's student id.
def _save_turn(
    db: Session,
    student_id: str,
    request: ChatRequest,
    response: ChatResponse,
    resolved: ConversationDetailData | None = None,
) -> ChatResponse:
    try:
        if request.conversation_id is None:
            conversation = ConversationRepository.create_conversation(
                student_id,
                mode=request.mode,
                title=title_from_question(request.question),
                session=db,
            )
        elif resolved is not None:
            conversation = resolved
        else:
            resolved_conversation = resolve_conversation(request, student_id, db)
            assert resolved_conversation is not None
            conversation = resolved_conversation

        ConversationRepository.add_message(
            student_id,
            conversation["id"],
            role="user",
            content=request.question,
            session=db,
        )
        ConversationRepository.add_message(
            student_id,
            conversation["id"],
            role="assistant",
            content=response.answer,
            sources=[source.model_dump() for source in response.sources],
            session=db,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    return response.model_copy(
        update={
            "conversation_id": conversation["id"],
            "conversation_title": conversation["title"],
        }
    )


# Answer one question through the RAG pipeline for the chosen assistant.
def answer(request: ChatRequest, student_id: str, db: Session) -> ChatResponse:
    resolved = resolve_conversation(request, student_id, db)
    response = pipeline.answer(request.question, request.mode)
    return _save_turn(db, student_id, request, response, resolved)


# Stream one answer as server-sent events: `delta` text, then `done` or `error`.
def stream(
    request: ChatRequest,
    student_id: str,
    db: Session,
    resolved: ConversationDetailData | None = None,
) -> Iterator[str]:
    # One server-sent event with a JSON body.
    def event(name: str, data: dict) -> str:
        return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

    try:
        for item in pipeline.stream(request.question, request.mode):
            if isinstance(item, ChatResponse):
                saved = _save_turn(db, student_id, request, item, resolved)
                yield event("done", saved.model_dump())
                return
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
