import smtplib
from email.message import EmailMessage

import config


class MailNotConfigured(RuntimeError):
    """Raised when the SMTP settings are missing from the environment."""


def is_configured():
    return all(
        (config.SMTP_HOST, config.SMTP_USER, config.SMTP_PASSWORD, config.SMTP_FROM)
    )


def send_email(to_email, subject, body):
    """Send a plain-text email through the configured SMTP server."""
    if not is_configured():
        raise MailNotConfigured("SMTP settings are missing")

    message = EmailMessage()
    message["From"] = config.SMTP_FROM
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content(body)

    if config.SMTP_PORT == 465:
        with smtplib.SMTP_SSL(
            config.SMTP_HOST, config.SMTP_PORT, timeout=config.SMTP_TIMEOUT
        ) as server:
            server.login(config.SMTP_USER, config.SMTP_PASSWORD)
            server.send_message(message)
    else:
        with smtplib.SMTP(
            config.SMTP_HOST, config.SMTP_PORT, timeout=config.SMTP_TIMEOUT
        ) as server:
            server.starttls()
            server.login(config.SMTP_USER, config.SMTP_PASSWORD)
            server.send_message(message)
