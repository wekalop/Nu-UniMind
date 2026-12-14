"""Keep the fixed conversation mock clean between tests."""

import pytest

from app.conversations import service


@pytest.fixture(autouse=True)
def fresh_conversations(monkeypatch: pytest.MonkeyPatch) -> None:
    """Give every test its own copy of the mock store, then restore the original."""
    monkeypatch.setattr(service, "_CONVERSATIONS", list(service._CONVERSATIONS))
