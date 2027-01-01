"""Outgoing email over SMTP. With no SMTP_HOST set (local development), the
message is printed to the server console instead of being sent.
"""

import logging
import smtplib
from email.message import EmailMessage

from app.config import get_settings

logger = logging.getLogger("uvicorn.error")


def send_email(to: str, subject: str, body: str) -> None:
    settings = get_settings()
    if not settings.smtp_host:
        logger.warning("SMTP not configured; email not sent.\nTo: %s\nSubject: %s\n\n%s", to, subject, body)
        return

    message = EmailMessage()
    # Some providers (Mailtrap) use a username that is not an email address.
    message["From"] = settings.email_from or "no-reply@bieals.example"
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as smtp:
            smtp.starttls()
            smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException):
        # The account is already saved; the applicant can request a new link.
        logger.exception("Could not send email")
