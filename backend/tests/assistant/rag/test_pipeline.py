from types import SimpleNamespace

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


def test_stream_yields_text_before_generation_finishes_and_finalizes_citations(fake, monkeypatch):
    fake(PASSAGES)
    generated = []

    def chunks(system, prompt):
        for text in ["Probation ", "below 2.0 [", "2]."]:
            generated.append(text)
            yield text

    monkeypatch.setattr(pipeline.llm, "stream", chunks)
    result = pipeline.stream("When am I on probation?", "academic")

    assert next(result) == "Probation "
    assert generated == ["Probation "]
    remaining = list(result)
    assert remaining[:-1] == ["below 2.0 [", "2]."]
    assert remaining[-1].answer == "Probation below 2.0 [1]."
    assert [source.page for source in remaining[-1].sources] == [20]


@pytest.mark.parametrize("mode", ["academic", "docs"])
def test_stream_without_passages_does_not_call_llm(fake, monkeypatch, mode):
    fake([])

    def unexpected(*args):
        pytest.fail("LLM must not run without passages")

    monkeypatch.setattr(pipeline.llm, "stream", unexpected)
    result = list(pipeline.stream("Hi", mode))
    assert len(result) == 1
    assert result[0].answer == pipeline.NOT_FOUND[mode]
    assert result[0].sources == []


def test_empty_llm_stream_returns_not_found(fake, monkeypatch):
    fake(PASSAGES)
    monkeypatch.setattr(pipeline.llm, "stream", lambda *args: iter([]))
    result = list(pipeline.stream("Hi", "academic"))
    assert result[0].answer == pipeline.NOT_FOUND["academic"]


def test_llm_stream_failure_after_text_is_a_safe_app_error(fake, monkeypatch):
    fake(PASSAGES)

    def broken(*args):
        yield "Partial"
        raise RuntimeError("private provider details")

    monkeypatch.setattr(pipeline.llm, "stream", broken)
    result = pipeline.stream("Hi", "academic")
    assert next(result) == "Partial"
    with pytest.raises(AppError) as error:
        next(result)
    assert error.value.code == "llm_unavailable"
    assert "private provider details" not in error.value.message


def test_llm_adapter_streams_provider_chunks_and_skips_empty_chunks(monkeypatch):
    calls = []

    def generate_content_stream(**kwargs):
        calls.append(kwargs)
        return iter(
            [
                SimpleNamespace(text="First "),
                SimpleNamespace(text=None),
                SimpleNamespace(text="second"),
            ]
        )

    client = SimpleNamespace(
        models=SimpleNamespace(generate_content_stream=generate_content_stream)
    )
    monkeypatch.setattr(pipeline.llm, "_client", lambda: client)

    assert list(pipeline.llm.stream("Rules", "Question")) == ["First ", "second"]
    assert calls[0]["contents"] == "Question"
    assert calls[0]["config"].system_instruction == "Rules"


def test_academic_prompt_says_who_the_student_is(fake):
    _, prompts = fake(PASSAGES)

    pipeline.answer("What does CSAI 201 need?", "academic")

    assert prompts[0].startswith(f"Student: {pipeline.DEMO_STUDENT}\n\nPassages:")


def test_docs_prompt_has_no_student_line(fake):
    _, prompts = fake(PASSAGES)

    pipeline.answer("How do I get a transcript?", "docs")

    assert prompts[0].startswith("Passages:")


def test_excerpt_joins_pdf_line_wraps_and_keeps_paragraphs():
    text = "CSCI 207: Data Structures\n\nPrerequisites: CSCI 112\nObject Oriented Programming"

    assert pipeline._excerpt(text) == (
        "CSCI 207: Data Structures\n\nPrerequisites: CSCI 112 Object Oriented Programming"
    )


def test_long_excerpt_is_cut_at_a_word():
    excerpt = pipeline._excerpt("word " * 100)

    assert excerpt.endswith("word…")
    assert len(excerpt) <= pipeline.EXCERPT_LENGTH + 1


def test_system_prompt_asks_for_plain_text():
    assert "no Markdown" in system_prompt("academic")
    assert "procedure documents" in system_prompt("docs")
