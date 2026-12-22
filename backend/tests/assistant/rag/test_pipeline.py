from types import SimpleNamespace

import pytest

from app.assistant.rag import pipeline
from app.assistant.rag.prompt import (
    REWRITE_PROMPT,
    build_card_prompt,
    build_prompt,
    system_prompt,
)
from app.assistant.rag.schemas import AnswerCard, CardCheck, Turn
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
NO_CARD = AnswerCard(verdict="none", checks=[], next_step=None, assumptions=None, follow_ups=[])


# A card the LLM could return for "Can I take CSAI 201?".
def card(**changes) -> AnswerCard:
    fields = {
        "verdict": "conditional",
        "checks": [CardCheck(status="met", text="CSCI 101 passed", sources=[1, 7])],
        "next_step": "Register for CSAI 201 in Spring.",
        "assumptions": "Assumes you pass CSCI 101.",
        "follow_ups": ["What if I fail CSCI 101?", "Can I take CSAI 201?", "  "],
    }
    return AnswerCard(**{**fields, **changes})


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
    def install(results, reply="Answer [1].", answer_card=NO_CARD):
        store = FakeStore(results)
        prompts = []
        monkeypatch.setattr(pipeline, "get_vector_store", lambda: store)
        monkeypatch.setattr(
            pipeline.llm, "generate", lambda system, prompt: prompts.append(prompt) or reply
        )

        # The card call: remember its prompt and return the fixed card.
        def generate_json(system, prompt, schema):
            assert schema is AnswerCard
            prompts.append(prompt)
            return answer_card

        monkeypatch.setattr(pipeline.llm, "generate_json", generate_json)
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


def test_docs_answer_returns_official_link_from_cited_guide(fake):
    url = "https://forms.example.edu/petition"
    result = passage(1, "Open the petition form and attach a PDF.").model_copy(
        update={"kind": "procedure", "source_url": url}
    )
    fake([result], reply="Open the petition form and attach a PDF [1].")

    response = pipeline.answer("How do I submit a petition?", "docs")

    assert response.answer == "Open the petition form and attach a PDF [1]."
    assert response.sources[0].source_url == url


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


# A decision answer gets a card whose source numbers match the renumbered answer.
def test_academic_answer_gets_a_card_with_renumbered_sources(fake):
    _, prompts = fake(PASSAGES, reply="Yes, if you pass CSCI 101 [2].", answer_card=card())

    response = pipeline.answer("Can I take CSAI 201?", "academic")

    assert response.structured.verdict == "conditional"
    assert [(c.status, c.text, c.sources) for c in response.structured.checks] == [
        ("pending", "CSCI 101 passed", [1])
    ]
    assert response.structured.next_step == "Register for CSAI 201 in Spring."
    assert response.structured.assumptions == "Assumes you pass CSCI 101."
    assert "[1] NU AI Bylaws 2019, page 20" in prompts[1]
    assert "Answer:\nYes, if you pass CSCI 101 [1]." in prompts[1]


# Follow-ups become question buttons, without blanks or a repeat of the question.
def test_follow_ups_become_question_suggestions(fake):
    fake(PASSAGES, answer_card=card())

    response = pipeline.answer("Can I take CSAI 201?", "academic")

    assert [(s.kind, s.label, s.question) for s in response.suggestions] == [
        ("question", "What if I fail CSCI 101?", "What if I fail CSCI 101?")
    ]


# At most three suggestions and five checks.
def test_card_lists_are_capped(fake):
    checks = [CardCheck(status="pending", text=f"Rule {n}", sources=[1]) for n in range(8)]
    fake(PASSAGES, answer_card=card(checks=checks, follow_ups=[f"Q{n}?" for n in range(6)]))

    response = pipeline.answer("Can I take CSAI 201?", "academic")

    assert len(response.structured.checks) == pipeline.MAX_CHECKS
    assert len(response.suggestions) == pipeline.MAX_SUGGESTIONS


# An answer that is not a decision has no card but keeps its suggestions.
def test_non_decision_answer_has_no_card(fake):
    fake(PASSAGES, answer_card=card(verdict="none"))

    response = pipeline.answer("Which courses need CSCI 101?", "academic")

    assert response.structured is None
    assert response.suggestions


# Docs answers never get a card, only suggestions.
def test_docs_answer_has_no_card(fake):
    fake(PASSAGES, answer_card=card())

    response = pipeline.answer("How do I get a transcript?", "docs")

    assert response.structured is None
    assert response.suggestions


# Nothing found: a "not found" card in Academic mode, without asking the LLM.
@pytest.mark.parametrize(("mode", "verdict"), [("academic", "not_found"), ("docs", None)])
def test_not_found_answer(fake, mode, verdict):
    _, prompts = fake([])

    response = pipeline.answer("Anything?", mode)

    assert prompts == []
    assert (response.structured.verdict if response.structured else None) == verdict
    assert response.suggestions == []


# An answer with no citations skips the card call.
def test_uncited_answer_skips_the_card(fake):
    _, prompts = fake(PASSAGES, reply="Hello! Ask me about your studies.")

    response = pipeline.answer("hi", "academic")

    assert len(prompts) == 1
    assert response.structured is None


# The card is extra: if its call fails, the answer is still returned.
def test_card_failure_keeps_the_answer(fake, monkeypatch):
    fake(PASSAGES)

    # Simulate Gemini refusing the card request.
    def broken(*args):
        raise RuntimeError("quota exceeded")

    monkeypatch.setattr(pipeline.llm, "generate_json", broken)
    response = pipeline.answer("Can I take CSAI 201?", "academic")

    assert response.answer == "Answer [1]."
    assert response.structured is None
    assert response.suggestions == []


# The streamed answer ends with the card too.
def test_stream_final_response_has_the_card(fake, monkeypatch):
    fake(PASSAGES, answer_card=card())
    monkeypatch.setattr(pipeline.llm, "stream", lambda *args: iter(["Yes [1]."]))

    final = list(pipeline.stream("Can I take CSAI 201?", "academic"))[-1]

    assert final.structured.verdict == "conditional"
    assert final.suggestions[0].label == "What if I fail CSCI 101?"


# The card prompt carries the student line, the question, the answer and the cited passages.
def test_card_prompt_has_the_answer_and_passages():
    prompt = build_card_prompt("Can I?", "Yes [1].", PASSAGES[:1], "AI student")

    assert prompt.startswith("Student: AI student\n\nStudent question: Can I?")
    assert "Answer:\nYes [1]." in prompt
    assert prompt.endswith("[1] NU AI Bylaws 2019, page 10\nCSAI 201 needs CSCI 101.")


# Academic search uses the student's own program and version, and the prompt says who they are.
def test_academic_uses_the_student_context(fake):
    store, prompts = fake(PASSAGES)
    student = pipeline.StudentContext(
        scope={"program": "bsc-cs", "curriculum_version": "2023"},
        description="BSc CS student, 2023 curriculum. Courses: CSCI 101 (A, Fall 2023)",
        has_record=True,
    )

    pipeline.answer("Can I take CSAI 201?", "academic", student)

    assert store.calls[0][2] == {"program": "bsc-cs", "curriculum_version": "2023"}
    assert prompts[0].startswith(f"Student: {student.description}")


RECORD = pipeline.NO_RECORD.model_copy(
    update={"has_record": True, "record": "Cumulative GPA: 3.21 over 60 graded credits"}
)


# The record reaches the Academic prompt, and never the Docs prompt.
def test_only_academic_prompts_have_the_record(fake):
    _, prompts = fake(PASSAGES)

    pipeline.answer("What is my GPA?", "academic", RECORD)
    pipeline.answer("What is my GPA?", "docs", RECORD)

    assert "Academic record:\nCumulative GPA: 3.21" in prompts[0]
    assert all("3.21" not in prompt for prompt in prompts[2:])


# An answer from the record cites no passage but still gets its card and follow-ups.
def test_record_answer_without_citations_gets_a_card(fake):
    fake(PASSAGES, reply="Yes, your record shows CSCI 101.", answer_card=card(verdict="yes"))

    response = pipeline.answer("Have I finished CSCI 101?", "academic", RECORD)

    assert response.sources == []
    assert response.structured.verdict == "yes"
    assert (response.structured.checks[0].status, response.structured.checks[0].sources) == (
        "met",
        [],
    )
    assert response.suggestions


# With no passage found, the record can still answer in Academic mode, streamed or not.
def test_record_answers_when_no_passage_is_found(fake, monkeypatch):
    fake([], reply="Your GPA is 3.21.")
    monkeypatch.setattr(pipeline.llm, "stream", lambda *args: iter(["Your GPA is 3.21."]))

    assert pipeline.answer("My GPA?", "academic", RECORD).answer == "Your GPA is 3.21."
    assert list(pipeline.stream("My GPA?", "academic", RECORD))[-1].answer == "Your GPA is 3.21."
    assert pipeline.answer("My GPA?", "docs", RECORD).answer == pipeline.NOT_FOUND["docs"]


# With a record, a check can be met or missing; without one it stays pending.
@pytest.mark.parametrize(("has_record", "status"), [(True, "met"), (False, "pending")])
def test_check_status_depends_on_the_record(fake, has_record, status):
    fake(PASSAGES, answer_card=card())
    student = pipeline.NO_RECORD.model_copy(update={"has_record": has_record})

    response = pipeline.answer("Can I take CSAI 201?", "academic", student)

    assert response.structured.checks[0].status == status


HISTORY = [
    Turn(role="user", content="Can I take AIS 301 Machine Learning?"),
    Turn(role="assistant", content="Yes, AIS 301 needs CSAI 201 [1]."),
]
FOLLOW_UP = "What about its credit hours?"
REWRITTEN = "What are the credit hours of AIS 301 Machine Learning?"


# The fake LLM, answering the rewrite call with `rewritten` and every other call with `reply`.
@pytest.fixture
def rewriter(fake, monkeypatch):
    # Install the fakes and return the store and the rewrite prompts the LLM was sent.
    def install(rewritten=REWRITTEN, reply="Three credit hours [1]."):
        store, prompts = fake(PASSAGES)
        rewrites = []

        # The rewrite call returns `rewritten` (or raises it); the answer call returns `reply`.
        def generate(system, prompt):
            if system != REWRITE_PROMPT:
                prompts.append(prompt)
                return reply
            rewrites.append(prompt)
            if isinstance(rewritten, Exception):
                raise rewritten
            return rewritten

        monkeypatch.setattr(pipeline.llm, "generate", generate)
        return store, prompts, rewrites

    return install


def test_follow_up_is_rewritten_before_the_search(rewriter):
    store, prompts, rewrites = rewriter()

    pipeline.answer(FOLLOW_UP, "academic", history=HISTORY)

    assert store.calls[0][1] == REWRITTEN
    assert rewrites[0].startswith("Recent conversation:\nStudent: Can I take AIS 301")
    assert rewrites[0].endswith(f"Follow-up question: {FOLLOW_UP}")
    assert f"Student question: {FOLLOW_UP}\nMeaning: {REWRITTEN}" in prompts[0]


def test_first_question_of_a_chat_is_not_rewritten(rewriter):
    store, prompts, rewrites = rewriter()

    pipeline.answer("Can I take AIS 301?", "academic")

    assert rewrites == []
    assert store.calls[0][1] == "Can I take AIS 301?"
    assert "Recent conversation" not in prompts[0]


def test_standalone_question_keeps_its_words(rewriter):
    question = "How many credits is CSCI 101?"
    store, prompts, _ = rewriter(rewritten=question)

    pipeline.answer(question, "academic", history=HISTORY)

    assert store.calls[0][1] == question
    assert "Meaning:" not in prompts[0]


@pytest.mark.parametrize("rewritten", [RuntimeError("quota exceeded"), "  "])
def test_failed_rewrite_uses_the_original_question(rewriter, rewritten):
    store, _, _ = rewriter(rewritten=rewritten)

    response = pipeline.answer(FOLLOW_UP, "academic", history=HISTORY)

    assert store.calls[0][1] == FOLLOW_UP
    assert response.answer == "Three credit hours [1]."


def test_answer_prompt_has_the_recent_conversation_before_the_passages():
    prompt = build_prompt(FOLLOW_UP, PASSAGES, history=HISTORY, standalone=REWRITTEN)

    recent = prompt.index("Recent conversation:")
    assert recent < prompt.index("Passages:")
    assert "Assistant: Yes, AIS 301 needs CSAI 201 [1]." in prompt
    assert "never cite or repeat a fact from the conversation" in system_prompt("academic")


def test_long_earlier_answers_are_cut_in_the_prompt():
    long = [Turn(role="assistant", content="word " * 400)]

    prompt = build_prompt("And then?", PASSAGES, history=long)

    line = next(line for line in prompt.splitlines() if line.startswith("Assistant:"))
    assert line.endswith("…")
    assert len(line) < 620


def test_streamed_follow_up_searches_the_rewritten_question(rewriter, monkeypatch):
    store, _, _ = rewriter()
    streamed = []

    # Remember the prompt and stream a short cited answer.
    def chunks(system, prompt):
        streamed.append(prompt)
        yield "Three credit hours [1]."

    monkeypatch.setattr(pipeline.llm, "stream", chunks)

    result = list(pipeline.stream(FOLLOW_UP, "docs", history=HISTORY))

    assert store.calls[0][:2] == ("procedure", REWRITTEN)
    assert "Recent conversation:" in streamed[0]
    assert result[-1].answer == "Three credit hours [1]."
