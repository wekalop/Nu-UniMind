import logging

import pytest

from app.core import email
from app.core.config import Settings
from app.core.email import LogEmailSender, SmtpEmailSender, get_email_sender


def test_without_smtp_emails_go_to_the_log(caplog):
    sender = get_email_sender(Settings(smtp_host=""))

    with caplog.at_level(logging.INFO):
        sender.send("a@nu.edu.eg", "Subject", "Code 123456")

    assert isinstance(sender, LogEmailSender)
    assert "Code 123456" in caplog.text


@pytest.mark.parametrize("env", ["staging", "production"])
def test_deployed_env_needs_smtp(env):
    settings = Settings(app_env=env, jwt_secret="real-secret", smtp_host="")

    with pytest.raises(RuntimeError):
        get_email_sender(settings)


def test_smtp_sender_logs_in_and_sends(monkeypatch):
    calls = []

    class FakeSmtp:
        def __init__(self, host, port, timeout):
            calls.append(("connect", host, port))

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def starttls(self):
            calls.append(("starttls",))

        def login(self, user, password):
            calls.append(("login", user, password))

        def send_message(self, message):
            calls.append(("send", message["To"], message["Subject"]))

    monkeypatch.setattr(email.smtplib, "SMTP", FakeSmtp)
    settings = Settings(smtp_host="smtp.test", smtp_user="user", smtp_password="pw")

    sender = get_email_sender(settings)
    sender.send("a@nu.edu.eg", "Subject", "Body")

    assert isinstance(sender, SmtpEmailSender)
    assert calls == [
        ("connect", "smtp.test", 587),
        ("starttls",),
        ("login", "user", "pw"),
        ("send", "a@nu.edu.eg", "Subject"),
    ]
