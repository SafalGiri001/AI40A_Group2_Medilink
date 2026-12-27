import inspect
import smtplib
import unittest
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

from werkzeug.security import check_password_hash

import config as app_config
from app.models.auth_security_model import (
    AuthSecurityModel,
    hash_secret,
    utc_now,
)
from app.models.database import Database
from app.models import schema
from app.models.user_model import UserModel
from app.services.email_service import (
    EmailDeliveryError,
    send_email,
    send_mfa_code_email,
    send_password_reset_email,
)


class PasswordResetTokenModelTests(unittest.TestCase):
    @patch("app.models.auth_security_model.Database")
    def test_creating_a_token_invalidates_previous_links_and_stores_a_hash(
        self, database_class
    ):
        db = database_class.return_value
        db.execute.side_effect = [1, 9]
        now = datetime(2026, 12, 22, 10, 0)
        expires = now + timedelta(minutes=30)
        model = AuthSecurityModel()

        token_id = model.create_password_reset_token(
            7, hash_secret("raw-token"), expires, now=now
        )

        self.assertEqual(token_id, 9)
        invalidate_call, insert_call = db.execute.call_args_list
        self.assertIn("UPDATE password_reset_tokens SET used_at", invalidate_call.args[0])
        self.assertEqual(invalidate_call.args[1], (now, 7))
        self.assertIn("INSERT INTO password_reset_tokens", insert_call.args[0])
        self.assertEqual(
            insert_call.args[1],
            (7, hash_secret("raw-token"), expires, now),
        )
        db.close.assert_called_once()
        db.transaction.assert_called_once()

    def test_raw_reset_tokens_are_never_used_as_the_storage_key(self):
        token = "secret-reset-token"
        digest = hash_secret(token)

        self.assertEqual(len(digest), 64)
        self.assertNotIn(token, digest)
        self.assertEqual(digest, hash_secret(token))

    @patch("app.models.auth_security_model.Database")
    def test_valid_token_lookup_requires_unused_and_unexpired_links(
        self, database_class
    ):
        db = database_class.return_value
        db.fetch_one.return_value = {"id": 3, "user_id": 7}
        now = datetime(2026, 12, 22, 10, 0)

        row = AuthSecurityModel().find_valid_password_reset_token(
            "digest", now=now
        )

        self.assertEqual(row["user_id"], 7)
        query, params = db.fetch_one.call_args.args
        self.assertIn("used_at IS NULL", query)
        self.assertIn("expires_at > %s", query)
        self.assertEqual(params, ("digest", now))
        db.close.assert_called_once()

    @patch("app.models.auth_security_model.Database")
    def test_consuming_a_token_marks_it_used(self, database_class):
        db = database_class.return_value
        db.execute_rowcount.return_value = 1
        now = datetime(2026, 12, 22, 10, 5)

        consumed = AuthSecurityModel().consume_password_reset_token(3, now=now)

        self.assertTrue(consumed)
        query, params = db.execute_rowcount.call_args.args
        self.assertIn("SET used_at=%s", query)
        self.assertIn("used_at IS NULL", query)
        self.assertEqual(params, (now, 3))
        db.close.assert_called_once()

    @patch("app.models.auth_security_model.Database")
    def test_consuming_an_already_used_token_reports_failure(self, database_class):
        db = database_class.return_value
        db.execute_rowcount.return_value = 0

        consumed = AuthSecurityModel().consume_password_reset_token(3)

        self.assertFalse(consumed)
        db.close.assert_called_once()

    def test_schema_creates_the_password_reset_tokens_table(self):
        source = inspect.getsource(schema.create_schema)

        self.assertIn("CREATE TABLE IF NOT EXISTS password_reset_tokens", source)
        self.assertIn("token_hash CHAR(64) NOT NULL UNIQUE", source)
        self.assertIn("expires_at DATETIME NOT NULL", source)
        self.assertIn("used_at DATETIME NULL", source)


class ChangePasswordTests(unittest.TestCase):
    @patch("app.models.user_model.Database")
    def test_change_password_stores_a_fresh_hash(self, database_class):
        db = database_class.return_value

        UserModel().change_password(7, "NewPass#2026")

        query, params = db.execute.call_args.args
        self.assertIn("UPDATE users SET password=%s WHERE id=%s", query)
        user_id, stored_hash = params[1], params[0]
        self.assertEqual(user_id, 7)
        self.assertNotEqual(stored_hash, "NewPass#2026")
        self.assertTrue(stored_hash.startswith(("scrypt:", "pbkdf2:")))
        self.assertTrue(check_password_hash(stored_hash, "NewPass#2026"))
        db.close.assert_called_once()


class EmailConfigTests(unittest.TestCase):
    def test_smtp_settings_are_shared_with_legacy_mail_aliases(self):
        settings = app_config.email_settings(
            {
                "SMTP_HOST": "smtp.example.com",
                "SMTP_PORT": "465",
                "SMTP_USER": "mailer@example.com",
                "SMTP_PASSWORD": "app-password",
                "SMTP_FROM": "MediLink <no-reply@example.com>",
                "SMTP_USE_TLS": "0",
                "SMTP_USE_SSL": "1",
                "SMTP_TIMEOUT": "15",
            }
        )

        self.assertEqual(settings["host"], "smtp.example.com")
        self.assertEqual(settings["port"], 465)
        self.assertEqual(settings["username"], "mailer@example.com")
        self.assertEqual(settings["password"], "app-password")
        self.assertEqual(settings["sender"], "MediLink <no-reply@example.com>")
        self.assertFalse(settings["use_tls"])
        self.assertTrue(settings["use_ssl"])
        self.assertEqual(settings["timeout"], 15.0)

    def test_legacy_mail_settings_are_used_when_smtp_values_are_absent(self):
        settings = app_config.email_settings(
            {
                "MAIL_SERVER": "mail.example.com",
                "MAIL_PORT": "2525",
                "MAIL_USERNAME": "legacy@example.com",
                "MAIL_PASSWORD": "legacy-password",
                "MAIL_USE_TLS": "false",
                "MAIL_USE_SSL": "1",
            }
        )

        self.assertEqual(settings["host"], "mail.example.com")
        self.assertEqual(settings["port"], 2525)
        self.assertEqual(settings["username"], "legacy@example.com")
        self.assertEqual(settings["sender"], "legacy@example.com")
        self.assertFalse(settings["use_tls"])
        self.assertTrue(settings["use_ssl"])
        self.assertEqual(app_config.SMTP_HOST, app_config.MAIL_SERVER)
        self.assertEqual(app_config.SMTP_PORT, app_config.MAIL_PORT)
        self.assertEqual(app_config.SMTP_USER, app_config.MAIL_USERNAME)
        self.assertEqual(app_config.SMTP_FROM, app_config.MAIL_DEFAULT_SENDER)

    def test_smtp_settings_take_precedence_when_both_groups_exist(self):
        settings = app_config.email_settings(
            {
                "SMTP_HOST": "smtp.example.com",
                "MAIL_SERVER": "mail.example.com",
                "SMTP_USER": "smtp-user",
                "MAIL_USERNAME": "mail-user",
            }
        )

        self.assertEqual(settings["host"], "smtp.example.com")
        self.assertEqual(settings["username"], "smtp-user")


class EmailServiceTests(unittest.TestCase):
    @patch("app.services.email_service.config")
    @patch("app.services.email_service.smtplib")
    def test_reset_email_is_sent_through_smtp(self, smtplib_module, config):
        config.MAIL_SERVER = "smtp.example.com"
        config.MAIL_PORT = 587
        config.MAIL_USE_TLS = True
        config.MAIL_USE_SSL = False
        config.MAIL_USERNAME = "mailer@example.com"
        config.MAIL_PASSWORD = "app-password"
        config.MAIL_DEFAULT_SENDER = "no-reply@example.com"
        config.MAIL_TIMEOUT_SECONDS = 10
        smtp = smtplib_module.SMTP.return_value.__enter__.return_value

        sent = send_password_reset_email(
            "asha@example.com",
            "https://medilink.test/reset-password?token=abc",
            30,
        )

        self.assertTrue(sent)
        smtplib_module.SMTP.assert_called_once_with(
            "smtp.example.com", 587, timeout=10
        )
        smtp.starttls.assert_called_once()
        smtp.login.assert_called_once_with("mailer@example.com", "app-password")
        message = smtp.send_message.call_args.args[0]
        self.assertEqual(message["To"], "asha@example.com")
        self.assertIn("Reset your MediLink password", message["Subject"])
        body = message.get_content()
        self.assertIn("https://medilink.test/reset-password?token=abc", body)
        self.assertIn("30 minutes", body)

    @patch("app.services.email_service.config")
    @patch("app.services.email_service.smtplib")
    def test_mfa_codes_are_included_in_the_account_email(
        self, smtplib_module, config
    ):
        config.MAIL_SERVER = "smtp.example.com"
        config.MAIL_PORT = 465
        config.MAIL_USE_TLS = False
        config.MAIL_USE_SSL = True
        config.MAIL_USERNAME = ""
        config.MAIL_PASSWORD = ""
        config.MAIL_DEFAULT_SENDER = "no-reply@example.com"
        config.MAIL_TIMEOUT_SECONDS = 10
        smtp = smtplib_module.SMTP_SSL.return_value.__enter__.return_value

        send_mfa_code_email("asha@example.com", "123456", 10)

        message = smtp.send_message.call_args.args[0]
        self.assertIn("two-step verification code is: 123456", message.get_content())
        self.assertIn("10 minutes", message.get_content())
        self.assertFalse(smtplib_module.SMTP.called)

    @patch("app.services.email_service.config")
    def test_local_development_writes_email_content_to_the_log(self, config):
        config.MAIL_SERVER = ""
        config.MAIL_DEFAULT_SENDER = "no-reply@example.com"

        with self.assertLogs("medilink.auth", level="INFO") as logs:
            sent = send_password_reset_email(
                "asha@example.com",
                "http://localhost:5000/reset-password?token=abc",
                30,
            )

        self.assertTrue(sent)
        self.assertIn(
            "http://localhost:5000/reset-password?token=abc", "\n".join(logs.output)
        )

    @patch("app.services.email_service.config")
    @patch("app.services.email_service.smtplib")
    def test_smtp_errors_raise_delivery_errors_and_are_logged(
        self, smtplib_module, config
    ):
        config.MAIL_SERVER = "smtp.example.com"
        config.MAIL_PORT = 587
        config.MAIL_USE_TLS = False
        config.MAIL_USE_SSL = False
        config.MAIL_USERNAME = ""
        config.MAIL_PASSWORD = ""
        config.MAIL_DEFAULT_SENDER = "no-reply@example.com"
        config.MAIL_TIMEOUT_SECONDS = 10
        smtplib_module.SMTP.side_effect = smtplib.SMTPException("offline")

        with self.assertLogs("medilink.auth", level="ERROR") as logs:
            with self.assertRaises(EmailDeliveryError):
                send_email("asha@example.com", "Subject", "Body")

        self.assertIn("Email delivery failed", "\n".join(logs.output))

    def test_utc_now_is_timezone_naive_for_mysql(self):
        self.assertIsNone(utc_now().tzinfo)


if __name__ == "__main__":
    unittest.main()
