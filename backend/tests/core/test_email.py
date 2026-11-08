import logging

import pytest

from app.core import email
from app.core.config import Settings
from app.core.email import LogEmailSender, SmtpEmailSender, get_email_sender


# Without SMTP_HOST the email, and the code, appear in the log.
def test_without_smtp_emails_go_to_the_log(caplog):
    sender = get_email_sender(Settings(smtp_host=""))

    with caplog.at_level(logging.INFO):
        sender.send("a@nu.edu.eg", "Subject", "Code 123456")

    assert isinstance(sender, LogEmailSender)
    assert "Code 123456" in caplog.text


# Staging and production refuse to send without SMTP.
@pytest.mark.parametrize("env", ["staging", "production"])
def test_deployed_env_needs_smtp(env):
    settings = Settings(app_env=env, jwt_secret="real-secret", smtp_host="")

    with pytest.raises(RuntimeError):
        get_email_sender(settings)


# The SMTP sender connects, starts TLS, logs in and sends, in that order.
def test_smtp_sender_logs_in_and_sends(monkeypatch):
    calls = []

    # Stands in for smtplib.SMTP and records each call.
    class FakeSmtp:
        # Record the connection.
        def __init__(self, host, port, timeout):
            calls.append(("connect", host, port))

        # Support `with`.
        def __enter__(self):
            return self

        # Support `with`; do not hide errors.
        def __exit__(self, *exc):
            return False

        # Record the switch to TLS.
        def starttls(self):
            calls.append(("starttls",))

        # Record the login.
        def login(self, user, password):
            calls.append(("login", user, password))

        # Record who the email went to and its subject.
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
