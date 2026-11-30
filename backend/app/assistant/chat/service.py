"""Chat logic.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

from app.assistant.chat.schemas import ChatRequest, ChatResponse, Mode, Source
from app.assistant.rag import pipeline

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
