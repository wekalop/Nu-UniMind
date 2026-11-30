import pytest

from app.assistant.rag import pipeline
from app.assistant.rag.prompt import build_prompt, system_prompt
from app.assistant.vector.schemas import SearchResult
from app.core.errors import AppError


# A bylaw passage as the Vector DB returns it.
def passage(page: int, text: str) -> SearchResult:
    return SearchResult(
        document_id="nu-itcs-ai-bylaws",
        title="NU AI Bylaws 2019",
        kind="bylaw",
        program="bsc-ai",
        curriculum_version="2019",
        version="2019",
        source_file="nu-ai-bylaws-2019.pdf",
        chunk_id=f"chunk-{page}",
        page=page,
        text=text,
        score=0.9,
    )


PASSAGES = [passage(10, "CSAI 201 needs CSCI 101."), passage(20, "Probation below GPA 2.0.")]


# A fake Vector DB that records how it was searched.
class FakeStore:
    def __init__(self, results):
        self.results = results
        self.calls = []

    # Return the fixed results and remember the arguments.
    def search(self, kind, query, filters=None, *, limit=3):
        self.calls.append((kind, query, filters))
        return self.results


# Swap in a fake Vector DB and a fake LLM that returns `reply`.
@pytest.fixture
def fake(monkeypatch):
    # Install the fakes for one test and return what they recorded.
    def install(results, reply="Answer [1]."):
        store = FakeStore(results)
        prompts = []
        monkeypatch.setattr(pipeline, "get_vector_store", lambda: store)
        monkeypatch.setattr(
            pipeline.llm, "generate", lambda system, prompt: prompts.append(prompt) or reply
        )
        return store, prompts

    return install


def test_academic_searches_the_ai_bylaws(fake):
    store, _ = fake(PASSAGES)

    pipeline.answer("What does CSAI 201 need?", "academic")

    assert store.calls == [("bylaw", "What does CSAI 201 need?", pipeline.DEMO_SCOPE)]


def test_docs_searches_procedures(fake):
    store, _ = fake(PASSAGES)

    pipeline.answer("How do I get a transcript?", "docs")

    assert store.calls[0][0] == "procedure"


def test_answer_keeps_only_cited_sources_renumbered(fake):
    fake(PASSAGES, reply="You are on probation below 2.0 [2].")

    response = pipeline.answer("When am I on probation?", "academic")

    assert response.answer == "You are on probation below 2.0 [1]."
    assert [(s.page, s.version) for s in response.sources] == [(20, "2019")]
    assert response.sources[0].excerpt == "Probation below GPA 2.0."


def test_unknown_citation_numbers_are_dropped(fake):
    fake(PASSAGES, reply="Needs CSCI 101 [1, 7]. Something else [9].")

    response = pipeline.answer("What does CSAI 201 need?", "academic")

    assert response.answer == "Needs CSCI 101 [1]. Something else ."
    assert len(response.sources) == 1


def test_no_passages_says_not_found_without_calling_the_llm(fake):
    _, prompts = fake([])

    response = pipeline.answer("Who is the dean?", "academic")

    assert response.answer == pipeline.NOT_FOUND["academic"]
    assert response.sources == []
    assert prompts == []


def test_answer_without_citations_has_no_sources(fake):
    fake(PASSAGES, reply="The bylaw passages you have do not cover it.")

    response = pipeline.answer("Who is the dean?", "academic")

    assert response.sources == []


def test_search_failure_is_a_503(monkeypatch):
    # Stand-in for a Vector DB that cannot be reached.
    def broken():
        raise ValueError("Fill VECTOR_DB_URL in the root .env")

    monkeypatch.setattr(pipeline, "get_vector_store", broken)

    with pytest.raises(AppError) as error:
        pipeline.answer("Hi", "academic")
    assert (error.value.status_code, error.value.code) == (503, "search_unavailable")


def test_llm_failure_is_a_503(fake, monkeypatch):
    fake(PASSAGES)

    # Stand-in for an LLM call that fails.
    def broken(system, prompt):
        raise RuntimeError("quota exceeded")

    monkeypatch.setattr(pipeline.llm, "generate", broken)

    with pytest.raises(AppError) as error:
        pipeline.answer("Hi", "academic")
    assert (error.value.status_code, error.value.code) == (503, "llm_unavailable")


def test_prompt_numbers_passages_and_ends_with_the_question():
    prompt = build_prompt("What does CSAI 201 need?", PASSAGES)

    assert "[1] NU AI Bylaws 2019, page 10\nCSAI 201 needs CSCI 101." in prompt
    assert "[2] NU AI Bylaws 2019, page 20" in prompt
    assert prompt.endswith("Student question: What does CSAI 201 need?")


def test_system_prompt_names_the_assistant_and_its_sources():
    assert "Academic Assistant" in system_prompt("academic")
    assert "bylaw passages" in system_prompt("academic")
    assert "procedure passages" in system_prompt("docs")
