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

    @classmethod
    def build_verification_message(cls, to_email, name, code):
        message = EmailMessage()
        message["Subject"] = "Your MediLink verification code"
        message["From"] = config.SMTP_FROM or config.SMTP_USER
        message["To"] = to_email
        greeting = f"Hi {name}," if name else "Hi,"
        message.set_content(
            f"{greeting}\n\n"
            f"Your MediLink verification code is: {code}\n\n"
            f"Enter it on the verification page to activate your account. "
            f"The code expires in {config.VERIFICATION_CODE_TTL_MINUTES} minutes.\n\n"
            "If you did not create a MediLink account, you can ignore this email.\n"
        )
        return message

    @classmethod
    def send_verification_code(cls, to_email, name, code):
        """Send a signup code. Returns 'smtp' or 'console' for the delivery route."""
        if not cls.is_smtp_configured():
            logger.warning(
                "SMTP is not configured; verification code for %s: %s", to_email, code
            )
            print(
                f"\n[MediLink] Verification code for {to_email}: {code} "
                "(SMTP_HOST is empty, so this was printed instead of emailed)\n",
                flush=True,
            )
            return "console"

        message = cls.build_verification_message(to_email, name, code)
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
        return "smtp"
