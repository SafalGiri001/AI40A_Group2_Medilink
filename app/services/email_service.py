"""Outgoing account emails for password resets and two-step verification."""

import logging
import smtplib
import ssl
from email.message import EmailMessage

import config

auth_logger = logging.getLogger("medilink.auth")


class EmailDeliveryError(RuntimeError):
    """Raised when an account email could not be handed to the mail server."""


def send_email(to_address, subject, body):
    """Send a plain-text email, or write it to the audit log in local dev."""
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = config.MAIL_DEFAULT_SENDER
    message["To"] = to_address
    message.set_content(body)

    if not config.MAIL_SERVER:
        auth_logger.info(
            "Email written to log for local delivery to=%s subject=%s\n%s",
            to_address,
            subject,
            body,
        )
        return True

    try:
        context = ssl.create_default_context()
        if config.MAIL_USE_SSL:
            with smtplib.SMTP_SSL(
                config.MAIL_SERVER,
                config.MAIL_PORT,
                timeout=config.MAIL_TIMEOUT_SECONDS,
                context=context,
            ) as smtp:
                if config.MAIL_USERNAME:
                    smtp.login(config.MAIL_USERNAME, config.MAIL_PASSWORD)
                smtp.send_message(message)
        else:
            with smtplib.SMTP(
                config.MAIL_SERVER,
                config.MAIL_PORT,
                timeout=config.MAIL_TIMEOUT_SECONDS,
            ) as smtp:
                if config.MAIL_USE_TLS:
                    smtp.starttls(context=context)
                if config.MAIL_USERNAME:
                    smtp.login(config.MAIL_USERNAME, config.MAIL_PASSWORD)
                smtp.send_message(message)
    except Exception as error:
        auth_logger.exception(
            "Email delivery failed to=%s subject=%s", to_address, subject
        )
        raise EmailDeliveryError("Could not send account email.") from error

    auth_logger.info("Email sent to=%s subject=%s", to_address, subject)
    return True


def send_password_reset_email(to_address, reset_url, expires_minutes):
    subject = "Reset your MediLink password"
    body = (
        "Hello,\n\n"
        "We received a request to reset your MediLink password.\n"
        f"Open this link to choose a new password: {reset_url}\n\n"
        f"This link expires in {expires_minutes} minutes. "
        "If you did not request a password reset, you can ignore this email.\n"
    )
    return send_email(to_address, subject, body)


def send_mfa_code_email(to_address, code, expires_minutes):
    subject = "Your MediLink verification code"
    body = (
        "Hello,\n\n"
        f"Your MediLink two-step verification code is: {code}\n\n"
        f"The code expires in {expires_minutes} minutes. "
        "If you did not try to sign in, change your password right away.\n"
    )
    return send_email(to_address, subject, body)
