"""Sending email. Always go through `get_email_sender()`.

With `SMTP_HOST` set, mail goes out over SMTP with STARTTLS (port 587). Without it, which is the
default for local development and tests, each email is written to the log instead. Staging and
production refuse to send without SMTP.
"""

import logging
import smtplib
from email.message import EmailMessage
from typing import Protocol

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


# The one interface the app uses to send email. Any class with this `send` method fits.
class EmailSender(Protocol):
    # Send one plain-text email to `to`.
    def send(self, to: str, subject: str, body: str) -> None: ...


# Development and tests: writes each email to the log instead of sending it.
class LogEmailSender:
    # Log the recipient, subject and body (so the verification code is visible locally).
    def send(self, to: str, subject: str, body: str) -> None:
        logger.info("Email to %s | %s | %s", to, subject, body)


# Real sending through an SMTP server (Gmail, Brevo and similar) with STARTTLS.
class SmtpEmailSender:
    # Keep the settings that hold the SMTP host, port, login and From address.
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    # Build the email, connect, switch to TLS, log in if a user is set, and send it.
    def send(self, to: str, subject: str, body: str) -> None:
        settings = self._settings
        message = EmailMessage()
        message["From"] = settings.smtp_from
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body)

        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            smtp.starttls()
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password.get_secret_value())
            smtp.send_message(message)


# Pick the sender: SMTP when SMTP_HOST is set, the log otherwise.
# Staging and production raise an error instead of silently logging codes.
def get_email_sender(settings: Settings | None = None) -> EmailSender:
    settings = settings or get_settings()
    if settings.smtp_host:
        return SmtpEmailSender(settings)
    if settings.is_deployed:
        raise RuntimeError(f"SMTP_HOST must be set when APP_ENV={settings.app_env}")
    return LogEmailSender()
