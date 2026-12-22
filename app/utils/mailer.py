import logging
import smtplib
from email.message import EmailMessage

import config


logger = logging.getLogger("medilink.mailer")


class Mailer:
    """Sends account emails over SMTP, or prints them to the console in local dev."""

    SMTP_TIMEOUT_SECONDS = 10

    @staticmethod
    def is_smtp_configured():
        return bool(config.SMTP_HOST)

    @staticmethod
    def _console_fallback(label, to_email, code):
        logger.warning(
            "SMTP is not configured; %s for %s: %s", label.lower(), to_email, code
        )
        print(
            f"\n[MediLink] {label} for {to_email}: {code} "
            "(SMTP_HOST is empty, so this was printed instead of emailed)\n",
            flush=True,
        )

    @classmethod
    def _deliver(cls, message):
        host = config.SMTP_HOST
        port = config.SMTP_PORT
        if config.SMTP_USE_SSL:
            with smtplib.SMTP_SSL(host, port, timeout=cls.SMTP_TIMEOUT_SECONDS) as server:
                if config.SMTP_USER:
                    server.login(config.SMTP_USER, config.SMTP_PASSWORD)
                server.send_message(message)
        else:
            with smtplib.SMTP(host, port, timeout=cls.SMTP_TIMEOUT_SECONDS) as server:
                if config.SMTP_USE_TLS:
                    server.starttls()
                if config.SMTP_USER:
                    server.login(config.SMTP_USER, config.SMTP_PASSWORD)
                server.send_message(message)

    @staticmethod
    def _build_message(subject, to_email, body):
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = config.SMTP_FROM or config.SMTP_USER
        message["To"] = to_email
        message.set_content(body)
        return message

    @classmethod
    def build_verification_message(cls, to_email, name, code):
        greeting = f"Hi {name}," if name else "Hi,"
        return cls._build_message(
            "Your MediLink verification code",
            to_email,
            f"{greeting}\n\n"
            f"Your MediLink verification code is: {code}\n\n"
            f"Enter it on the verification page to activate your account. "
            f"The code expires in {config.VERIFICATION_CODE_TTL_MINUTES} minutes.\n\n"
            "If you did not create a MediLink account, you can ignore this email.\n",
        )

    @classmethod
    def build_password_reset_message(cls, to_email, name, code):
        greeting = f"Hi {name}," if name else "Hi,"
        return cls._build_message(
            "Your MediLink password reset code",
            to_email,
            f"{greeting}\n\n"
            f"Your MediLink password reset code is: {code}\n\n"
            f"Enter it on the reset page to choose a new password. "
            f"The code expires in {config.VERIFICATION_CODE_TTL_MINUTES} minutes.\n\n"
            "If you did not ask to reset your password, you can ignore this email.\n",
        )

    @classmethod
    def send_verification_code(cls, to_email, name, code):
        """Send a signup code. Returns 'smtp' or 'console' for the delivery route."""
        if not cls.is_smtp_configured():
            cls._console_fallback("Verification code", to_email, code)
            return "console"
        cls._deliver(cls.build_verification_message(to_email, name, code))
        return "smtp"

    @classmethod
    def send_password_reset_code(cls, to_email, name, code):
        """Send a password reset code. Returns 'smtp' or 'console'."""
        if not cls.is_smtp_configured():
            cls._console_fallback("Password reset code", to_email, code)
            return "console"
        cls._deliver(cls.build_password_reset_message(to_email, name, code))
        return "smtp"
