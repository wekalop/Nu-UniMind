"""Chat logic.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

import json
from collections.abc import Iterator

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
from app.core.errors import AppError
from app.core.logging import request_id_var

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


# Answer one question through the RAG pipeline for the chosen assistant.
def answer(request: ChatRequest) -> ChatResponse:
    return pipeline.answer(request.question, request.mode)


# Stream one answer as server-sent events: `delta` text, then `done` or `error`.
def stream(request: ChatRequest) -> Iterator[str]:
    # One server-sent event with a JSON body.
    def event(name: str, data: dict) -> str:
        return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

    try:
        for item in pipeline.stream(request.question, request.mode):
            if isinstance(item, ChatResponse):
                yield event("done", item.model_dump())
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
