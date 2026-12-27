"""
Configurable SMTP email sender for password resets and notifications.
Never logs tokens or passwords.
"""
import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger(__name__)


def is_smtp_configured() -> bool:
    return bool(settings.SMTP_HOST and settings.SMTP_FROM_EMAIL)


def send_email(to_email: str, subject: str, body_text: str) -> bool:
    """
    Sends an email over configured SMTP.
    Returns True on success, False if SMTP is not configured or send fails.
    """
    if not is_smtp_configured():
        logger.warning("SMTP is not configured; email delivery skipped.")
        return False

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = settings.SMTP_FROM_EMAIL
    msg["To"] = to_email
    msg.set_content(body_text)

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            if settings.SMTP_USE_TLS:
                server.starttls()
            if settings.SMTP_USERNAME:
                server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return True
    except Exception as exc:
        logger.error(f"SMTP email delivery failed: {type(exc).__name__}")
        return False


def send_password_reset_email(to_email: str, reset_link: str) -> bool:
    subject = f"{settings.APP_NAME} — Password Reset Request"
    body = (
        f"Hello,\n\n"
        f"A password reset was requested for your {settings.APP_NAME} account.\n"
        f"Use the link below within {settings.RESET_TOKEN_EXPIRATION_MINUTES} minutes:\n\n"
        f"{reset_link}\n\n"
        f"If you did not request this, you can safely ignore this message.\n"
    )
    return send_email(to_email, subject, body)
