import io
import unittest
from contextlib import contextmanager, redirect_stdout
from unittest.mock import MagicMock, patch

import config
from app.models.email_verification_model import (
    EmailVerificationModel,
    PasswordResetModel,
)
from app.utils.mailer import Mailer


class MailerTests(unittest.TestCase):
    def test_console_fallback_prints_the_code_when_smtp_is_not_configured(self):
        output = io.StringIO()
        with patch.object(config, "SMTP_HOST", ""), redirect_stdout(output):
            route = Mailer.send_verification_code(
                "asha@example.com", "Asha Rai", "123456"
            )

        self.assertEqual(route, "console")
        self.assertIn("asha@example.com", output.getvalue())
        self.assertIn("123456", output.getvalue())

    def test_verification_message_contains_the_code_and_sender(self):
        with patch.object(config, "SMTP_FROM", "no-reply@medilink.test"):
            message = Mailer.build_verification_message(
                "asha@example.com", "Asha Rai", "123456"
            )

        self.assertEqual(message["To"], "asha@example.com")
        self.assertEqual(message["From"], "no-reply@medilink.test")
        self.assertIn("123456", message.get_content())
        self.assertIn("Asha Rai", message.get_content())

    def test_smtp_delivery_uses_starttls_and_login(self):
        server = MagicMock()
        server.__enter__.return_value = server
        with patch.object(config, "SMTP_HOST", "smtp.example.com"), patch.object(
            config, "SMTP_PORT", 587
        ), patch.object(config, "SMTP_USER", "user@example.com"), patch.object(
            config, "SMTP_PASSWORD", "app-password"
        ), patch.object(config, "SMTP_FROM", "user@example.com"), patch.object(
            config, "SMTP_USE_TLS", True
        ), patch.object(
            config, "SMTP_USE_SSL", False
        ), patch(
            "app.utils.mailer.smtplib.SMTP", return_value=server
        ) as smtp:
            route = Mailer.send_verification_code(
                "asha@example.com", "Asha Rai", "123456"
            )

        self.assertEqual(route, "smtp")
        smtp.assert_called_once_with("smtp.example.com", 587, timeout=10)
        server.starttls.assert_called_once_with()
        server.login.assert_called_once_with("user@example.com", "app-password")
        server.send_message.assert_called_once()


class FakeDatabase:
    def __init__(self, row=None):
        self.row = row
        self.executed = []
        self.last_fetch = None

    @contextmanager
    def transaction(self):
        yield self

    def fetch_one(self, query, params=None):
        self.last_fetch = (query, params)
        return self.row

    def execute(self, query, params=None):
        self.executed.append((query, params))

    def close(self):
        pass


class EmailVerificationModelTests(unittest.TestCase):
    def test_generated_code_is_six_digits(self):
        for _ in range(20):
            code = EmailVerificationModel.generate_code()
            self.assertRegex(code, r"^\d{6}$")

    def test_hash_is_deterministic_and_hides_the_plain_code(self):
        first = EmailVerificationModel.hash_code("123456")
        second = EmailVerificationModel.hash_code("123456")

        self.assertEqual(first, second)
        self.assertEqual(len(first), 64)
        self.assertNotIn("123456", first)

    def test_issue_code_replaces_old_codes_and_stores_only_the_hash(self):
        fake_db = FakeDatabase()
        with patch(
            "app.models.email_verification_model.Database", return_value=fake_db
        ):
            code = EmailVerificationModel().issue_code(7)

        delete_sql, delete_params = fake_db.executed[0]
        insert_sql, insert_params = fake_db.executed[1]
        self.assertIn("DELETE FROM email_verification_codes", delete_sql)
        self.assertEqual(delete_params, (7, "signup"))
        self.assertIn("INSERT INTO email_verification_codes", insert_sql)
        self.assertEqual(insert_params[0], 7)
        self.assertEqual(
            insert_params[1], EmailVerificationModel.hash_code(code)
        )
        self.assertNotEqual(insert_params[1], code)
        self.assertEqual(
            insert_params[2], config.VERIFICATION_CODE_TTL_MINUTES
        )
        self.assertEqual(insert_params[3], "signup")

    def test_password_reset_model_uses_its_own_purpose(self):
        fake_db = FakeDatabase()
        with patch(
            "app.models.email_verification_model.Database", return_value=fake_db
        ):
            code = PasswordResetModel().issue_code(7)

        delete_params = fake_db.executed[0][1]
        insert_params = fake_db.executed[1][1]
        self.assertEqual(delete_params, (7, "password_reset"))
        self.assertEqual(insert_params[3], "password_reset")
        self.assertEqual(insert_params[1], EmailVerificationModel.hash_code(code))

    def test_password_reset_verify_filters_by_purpose_and_verifies_email(self):
        fake_db = FakeDatabase(
            {
                "id": 1,
                "code_hash": EmailVerificationModel.hash_code("123456"),
                "attempts": 0,
                "is_expired": 0,
            }
        )
        with patch(
            "app.models.email_verification_model.Database", return_value=fake_db
        ):
            status = PasswordResetModel().verify(7, "123456")

        self.assertEqual(status, "ok")
        select_sql, select_params = fake_db.last_fetch
        self.assertIn("purpose = %s", select_sql)
        self.assertEqual(select_params, (7, "password_reset"))
        delete_sql, delete_params = fake_db.executed[-1]
        self.assertIn("DELETE FROM email_verification_codes", delete_sql)
        self.assertEqual(delete_params, (7, "password_reset"))
        statements = [query for query, _ in fake_db.executed]
        self.assertTrue(
            any("UPDATE users SET email_verified = 1" in query for query in statements)
        )

    def test_verify_marks_user_verified_and_removes_the_code(self):
        fake_db = FakeDatabase(
            {
                "id": 1,
                "code_hash": EmailVerificationModel.hash_code("123456"),
                "attempts": 0,
                "is_expired": 0,
            }
        )
        with patch(
            "app.models.email_verification_model.Database", return_value=fake_db
        ):
            status = EmailVerificationModel().verify(7, "123456")

        self.assertEqual(status, "ok")
        statements = [query for query, _ in fake_db.executed]
        self.assertTrue(
            any("UPDATE users SET email_verified = 1" in query for query in statements)
        )
        self.assertTrue(
            any("DELETE FROM email_verification_codes" in query for query in statements)
        )

    def test_verify_rejects_a_wrong_code_and_counts_the_attempt(self):
        fake_db = FakeDatabase(
            {
                "id": 1,
                "code_hash": EmailVerificationModel.hash_code("123456"),
                "attempts": 0,
                "is_expired": 0,
            }
        )
        with patch(
            "app.models.email_verification_model.Database", return_value=fake_db
        ):
            status = EmailVerificationModel().verify(7, "000000")

        self.assertEqual(status, "invalid")
        update_sql, update_params = fake_db.executed[0]
        self.assertIn("attempts = %s", update_sql)
        self.assertEqual(update_params, (1, 1))

    def test_verify_locks_after_too_many_attempts(self):
        fake_db = FakeDatabase(
            {
                "id": 1,
                "code_hash": EmailVerificationModel.hash_code("123456"),
                "attempts": 0,
                "is_expired": 0,
            }
        )
        with patch(
            "app.models.email_verification_model.Database", return_value=fake_db
        ), patch.object(config, "VERIFICATION_MAX_ATTEMPTS", 1):
            status = EmailVerificationModel().verify(7, "000000")

        self.assertEqual(status, "locked")

    def test_verify_rejects_expired_and_missing_codes(self):
        expired_db = FakeDatabase(
            {
                "id": 1,
                "code_hash": EmailVerificationModel.hash_code("123456"),
                "attempts": 0,
                "is_expired": 1,
            }
        )
        with patch(
            "app.models.email_verification_model.Database", return_value=expired_db
        ):
            self.assertEqual(EmailVerificationModel().verify(7, "123456"), "expired")

        with patch(
            "app.models.email_verification_model.Database",
            return_value=FakeDatabase(None),
        ):
            self.assertEqual(EmailVerificationModel().verify(7, "123456"), "missing")


if __name__ == "__main__":
    unittest.main()
