import pytest

from app.core.errors import NotFoundError
from app.db.conversation_repository import ConversationRepository
from app.db.models import Student


def _student(db, *, name: str = "Chat Student") -> Student:
    student = Student(name=name, record_source="self")
    db.add(student)
    db.flush()
    return student


def test_create_conversation_for_student(db) -> None:
    student = _student(db)

    convo = ConversationRepository.create_conversation(
        student.id, mode="academic", title="Can I take ML?", session=db
    )

    assert convo["id"] > 0
    assert convo["title"] == "Can I take ML?"
    assert convo["mode"] == "academic"
    assert convo["messages"] == []
    assert convo["updated_at"] == convo["created_at"]


def test_add_message_persists_sources_and_order(db) -> None:
    student = _student(db)
    convo = ConversationRepository.create_conversation(
        student.id, mode="docs", title="Transcript", session=db
    )

    user = ConversationRepository.add_message(
        student.id,
        convo["id"],
        role="user",
        content="How do I request a transcript?",
        session=db,
    )
    assistant = ConversationRepository.add_message(
        student.id,
        convo["id"],
        role="assistant",
        content="Use the registrar form.",
        sources=[{"title": "Transcript procedure", "page": 1, "version": "2026"}],
        session=db,
    )

    detail = ConversationRepository.get_conversation(student.id, convo["id"], session=db)

    assert [m["id"] for m in detail["messages"]] == [user["id"], assistant["id"]]
    assert detail["messages"][0]["role"] == "user"
    assert detail["messages"][0]["sources"] == []
    assert detail["messages"][1]["role"] == "assistant"
    assert detail["messages"][1]["sources"][0]["title"] == "Transcript procedure"
    assert detail["updated_at"] == detail["messages"][-1]["created_at"]


def test_list_conversations_is_scoped_newest_first_and_filterable(db) -> None:
    owner = _student(db, name="Owner")
    other = _student(db, name="Other")

    c1 = ConversationRepository.create_conversation(
        owner.id, mode="academic", title="Old", session=db
    )
    c2 = ConversationRepository.create_conversation(owner.id, mode="docs", title="Docs", session=db)
    c3 = ConversationRepository.create_conversation(
        owner.id, mode="academic", title="Newest", session=db
    )
    ConversationRepository.create_conversation(
        other.id, mode="academic", title="Other student", session=db
    )

    # Make c3 the newest by latest message time.
    ConversationRepository.add_message(owner.id, c1["id"], role="user", content="old", session=db)
    ConversationRepository.add_message(owner.id, c3["id"], role="user", content="new", session=db)
    # c2 has no messages; list order is by latest message time desc then conversation id.
    _ = c2

    listed = ConversationRepository.list_conversations(owner.id, session=db)

    assert listed["total"] == 3
    assert [c["id"] for c in listed["conversations"]][0] == c3["id"]
    assert {c["id"] for c in listed["conversations"]} == {c1["id"], c2["id"], c3["id"]}
    assert all(c["id"] != other.id for c in listed["conversations"])

    docs_only = ConversationRepository.list_conversations(owner.id, mode="docs", session=db)
    assert docs_only["total"] == 1
    assert docs_only["conversations"][0]["id"] == c2["id"]
    assert docs_only["conversations"][0]["message_count"] == 0

    page = ConversationRepository.list_conversations(owner.id, limit=1, offset=1, session=db)
    assert page["total"] == 3
    assert len(page["conversations"]) == 1


def test_get_conversation_hides_other_students_conversation(db) -> None:
    owner = _student(db, name="Owner")
    other = _student(db, name="Other")
    convo = ConversationRepository.create_conversation(
        owner.id, mode="academic", title="Private", session=db
    )

    with pytest.raises(NotFoundError):
        ConversationRepository.get_conversation(other.id, convo["id"], session=db)

    with pytest.raises(NotFoundError):
        ConversationRepository.get_conversation(owner.id, 999999999, session=db)


def test_add_message_rejects_foreign_conversation(db) -> None:
    owner = _student(db, name="Owner")
    other = _student(db, name="Other")
    convo = ConversationRepository.create_conversation(
        owner.id, mode="academic", title="Private", session=db
    )

    with pytest.raises(NotFoundError):
        ConversationRepository.add_message(
            other.id, convo["id"], role="user", content="steal", session=db
        )


def test_rename_updates_title_without_changing_updated_at(db) -> None:
    student = _student(db)
    convo = ConversationRepository.create_conversation(
        student.id, mode="academic", title="Old title", session=db
    )
    ConversationRepository.add_message(
        student.id, convo["id"], role="user", content="Question", session=db
    )
    before = ConversationRepository.get_conversation(student.id, convo["id"], session=db)

    renamed = ConversationRepository.rename_conversation(
        student.id, convo["id"], "New title", session=db
    )

    assert renamed["title"] == "New title"
    assert renamed["updated_at"] == before["updated_at"]
    assert renamed["message_count"] == 1
    assert (
        ConversationRepository.get_conversation(student.id, convo["id"], session=db)["title"]
        == "New title"
    )

    with pytest.raises(NotFoundError):
        ConversationRepository.rename_conversation(student.id, 999999999, "Missing", session=db)


def test_delete_removes_conversation_and_hides_it(db) -> None:
    student = _student(db)
    convo = ConversationRepository.create_conversation(
        student.id, mode="docs", title="Delete me", session=db
    )
    ConversationRepository.add_message(
        student.id, convo["id"], role="user", content="Question", session=db
    )

    ConversationRepository.delete_conversation(student.id, convo["id"], session=db)

    with pytest.raises(NotFoundError):
        ConversationRepository.get_conversation(student.id, convo["id"], session=db)
    with pytest.raises(NotFoundError):
        ConversationRepository.delete_conversation(student.id, convo["id"], session=db)
