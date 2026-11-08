"""Chat logic.

Plain Python, no FastAPI imports, callable from tests and other modules.
"""

from app.chat.schemas import ChatRequest, ChatResponse, Mode, Source

MOCK_ANSWERS: dict[Mode, ChatResponse] = {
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


# Mock: return the fixed answer for the chosen mode. The RAG pipeline replaces this.
def answer(request: ChatRequest) -> ChatResponse:
    return MOCK_ANSWERS[request.mode]
