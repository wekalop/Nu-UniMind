"""Conversation and message repository functions.

This module owns DB reads/writes for chat history and chat persistence.
Routers/services call these functions; no FastAPI imports.
"""

from __future__ import annotations

from typing import Any, TypedDict

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import NotFoundError
from app.db.models import Conversation, Message, Student
from app.db.session import get_sessionmaker


class ConversationSummaryData(TypedDict):
    id: int
    title: str
    mode: str
    created_at: Any
    updated_at: Any
    message_count: int


class ConversationListData(TypedDict):
    conversations: list[ConversationSummaryData]
    total: int


class MessageData(TypedDict):
    id: int
    role: str
    content: str
    sources: list[dict[str, Any]]
    created_at: Any


class ConversationDetailData(TypedDict):
    id: int
    title: str
    mode: str
    created_at: Any
    updated_at: Any
    messages: list[MessageData]


def _student_db_id(student_id: str | int) -> int:
    try:
        return int(student_id)
    except (TypeError, ValueError) as exc:
        raise NotFoundError("Student not found") from exc


def _owned_conversation(
    session: Session, *, student_id: str | int, conversation_id: int
) -> Conversation:
    sid = _student_db_id(student_id)
    conversation = session.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.student_id == sid,
        )
    )
    if conversation is None:
        # Same message for missing/foreign ids so the API does not leak existence.
        raise NotFoundError("Conversation not found")
    return conversation


def _message_data(message: Message) -> MessageData:
    sources = message.sources if isinstance(message.sources, list) else []
    return {
        "id": message.id,
        "role": message.role,
        "content": message.content,
        "sources": sources,
        "created_at": message.created_at,
    }


def _create_conversation(
    session: Session, *, student_id: str | int, mode: str, title: str | None
) -> ConversationDetailData:
    sid = _student_db_id(student_id)
    student = session.scalar(select(Student.id).where(Student.id == sid))
    if student is None:
        raise NotFoundError("Student not found")

    conversation = Conversation(student_id=sid, mode=mode, title=title)
    session.add(conversation)
    session.flush()
    session.refresh(conversation)
    return {
        "id": conversation.id,
        "title": conversation.title or "",
        "mode": conversation.mode,
        "created_at": conversation.created_at,
        "updated_at": conversation.created_at,
        "messages": [],
    }


def _add_message(
    session: Session,
    *,
    student_id: str | int,
    conversation_id: int,
    role: str,
    content: str,
    sources: list[dict[str, Any]] | None,
) -> MessageData:
    conversation = _owned_conversation(
        session, student_id=student_id, conversation_id=conversation_id
    )
    message = Message(
        conversation_id=conversation.id,
        role=role,
        content=content,
        sources=sources or [],
    )
    session.add(message)
    session.flush()
    session.refresh(message)
    return _message_data(message)


def _list_conversations(
    session: Session,
    *,
    student_id: str | int,
    mode: str | None,
    limit: int,
    offset: int,
) -> ConversationListData:
    sid = _student_db_id(student_id)

    base = select(Conversation.id).where(Conversation.student_id == sid)
    if mode is not None:
        base = base.where(Conversation.mode == mode)
    total = session.scalar(select(func.count()).select_from(base.subquery())) or 0

    latest_message_at = func.max(Message.created_at).label("latest_message_at")
    message_count = func.count(Message.id).label("message_count")
    stmt = (
        select(Conversation, message_count, latest_message_at)
        .outerjoin(Message, Message.conversation_id == Conversation.id)
        .where(Conversation.student_id == sid)
        .group_by(Conversation.id)
    )
    if mode is not None:
        stmt = stmt.where(Conversation.mode == mode)
    stmt = (
        stmt.order_by(
            func.coalesce(latest_message_at, Conversation.created_at).desc(),
            Conversation.id.desc(),
        )
        .limit(limit)
        .offset(offset)
    )

    rows = session.execute(stmt).all()
    conversations: list[ConversationSummaryData] = []
    for conversation, count, latest_at in rows:
        conversations.append(
            {
                "id": conversation.id,
                "title": conversation.title or "",
                "mode": conversation.mode,
                "created_at": conversation.created_at,
                "updated_at": latest_at or conversation.created_at,
                "message_count": int(count),
            }
        )

    return {"conversations": conversations, "total": int(total)}


def _get_conversation(
    session: Session, *, student_id: str | int, conversation_id: int
) -> ConversationDetailData:
    sid = _student_db_id(student_id)
    conversation = session.scalar(
        select(Conversation)
        .where(Conversation.id == conversation_id, Conversation.student_id == sid)
        .options(selectinload(Conversation.messages))
    )
    if conversation is None:
        raise NotFoundError("Conversation not found")

    messages = sorted(conversation.messages, key=lambda message: (message.created_at, message.id))
    updated_at = messages[-1].created_at if messages else conversation.created_at
    return {
        "id": conversation.id,
        "title": conversation.title or "",
        "mode": conversation.mode,
        "created_at": conversation.created_at,
        "updated_at": updated_at,
        "messages": [_message_data(message) for message in messages],
    }


# Rename one of the student's conversations and return its sidebar row.
def _rename_conversation(
    session: Session, *, student_id: str | int, conversation_id: int, title: str
) -> ConversationSummaryData:
    conversation = _owned_conversation(
        session, student_id=student_id, conversation_id=conversation_id
    )
    conversation.title = title
    session.flush()
    count, latest_at = session.execute(
        select(func.count(Message.id), func.max(Message.created_at)).where(
            Message.conversation_id == conversation.id
        )
    ).one()
    return {
        "id": conversation.id,
        "title": conversation.title or "",
        "mode": conversation.mode,
        "created_at": conversation.created_at,
        "updated_at": latest_at or conversation.created_at,
        "message_count": int(count),
    }


# Delete one of the student's conversations; its messages go with it (cascade).
def _delete_conversation(session: Session, *, student_id: str | int, conversation_id: int) -> None:
    conversation = _owned_conversation(
        session, student_id=student_id, conversation_id=conversation_id
    )
    session.delete(conversation)
    session.flush()


class ConversationRepository:
    """DB access for conversations and messages."""

    @staticmethod
    def create_conversation(
        student_id: str | int,
        *,
        mode: str,
        title: str | None = None,
        session: Session | None = None,
    ) -> ConversationDetailData:
        if session is not None:
            return _create_conversation(session, student_id=student_id, mode=mode, title=title)
        with get_sessionmaker()() as owned:
            data = _create_conversation(owned, student_id=student_id, mode=mode, title=title)
            owned.commit()
            return data

    @staticmethod
    def add_message(
        student_id: str | int,
        conversation_id: int,
        *,
        role: str,
        content: str,
        sources: list[dict[str, Any]] | None = None,
        session: Session | None = None,
    ) -> MessageData:
        if session is not None:
            return _add_message(
                session,
                student_id=student_id,
                conversation_id=conversation_id,
                role=role,
                content=content,
                sources=sources,
            )
        with get_sessionmaker()() as owned:
            data = _add_message(
                owned,
                student_id=student_id,
                conversation_id=conversation_id,
                role=role,
                content=content,
                sources=sources,
            )
            owned.commit()
            return data

    @staticmethod
    def list_conversations(
        student_id: str | int,
        *,
        mode: str | None = None,
        limit: int = 50,
        offset: int = 0,
        session: Session | None = None,
    ) -> ConversationListData:
        if session is not None:
            return _list_conversations(
                session, student_id=student_id, mode=mode, limit=limit, offset=offset
            )
        with get_sessionmaker()() as owned:
            return _list_conversations(
                owned, student_id=student_id, mode=mode, limit=limit, offset=offset
            )

    @staticmethod
    def get_conversation(
        student_id: str | int,
        conversation_id: int,
        *,
        session: Session | None = None,
    ) -> ConversationDetailData:
        if session is not None:
            return _get_conversation(
                session, student_id=student_id, conversation_id=conversation_id
            )
        with get_sessionmaker()() as owned:
            return _get_conversation(owned, student_id=student_id, conversation_id=conversation_id)

    # Rename a conversation; with `session`, the caller commits.
    @staticmethod
    def rename_conversation(
        student_id: str | int,
        conversation_id: int,
        title: str,
        *,
        session: Session | None = None,
    ) -> ConversationSummaryData:
        if session is not None:
            return _rename_conversation(
                session, student_id=student_id, conversation_id=conversation_id, title=title
            )
        with get_sessionmaker()() as owned:
            data = _rename_conversation(
                owned, student_id=student_id, conversation_id=conversation_id, title=title
            )
            owned.commit()
            return data

    # Delete a conversation; with `session`, the caller commits.
    @staticmethod
    def delete_conversation(
        student_id: str | int,
        conversation_id: int,
        *,
        session: Session | None = None,
    ) -> None:
        if session is not None:
            _delete_conversation(session, student_id=student_id, conversation_id=conversation_id)
            return
        with get_sessionmaker()() as owned:
            _delete_conversation(owned, student_id=student_id, conversation_id=conversation_id)
            owned.commit()
