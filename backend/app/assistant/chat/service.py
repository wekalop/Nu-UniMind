"""Chat logic.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

import json
from collections.abc import Iterator

from app.assistant.chat.schemas import ChatRequest, ChatResponse, Mode, Source
from app.assistant.rag import pipeline
from app.core.errors import AppError
from app.core.logging import request_id_var

# Sample answers shown in the API docs (docs/openapi.json). Real answers come from the pipeline.
EXAMPLE_ANSWERS: dict[Mode, ChatResponse] = {
    "academic": ChatResponse(
        answer="Mock answer: you can take this course next semester.",
        sources=[
            Source(
                title="Mock bylaw",
                page=12,
                version="2023",
                excerpt="Mock excerpt from the bylaw.",
                document_id="mock-bylaw-2023",
            )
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


def stream(request: ChatRequest) -> Iterator[str]:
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
