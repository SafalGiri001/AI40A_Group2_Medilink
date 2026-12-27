import inspect
import unittest
from datetime import timedelta
from unittest.mock import MagicMock, patch

from werkzeug.security import generate_password_hash

import config
from app.models.auth_security_model import (
    hash_mfa_code,
    hash_secret,
    utc_now,
)
from app.models.database import Database
from app.models import schema
from app.models.user_model import UserModel
from app.services.email_service import EmailDeliveryError
from tests.auth_helpers import create_auth_test_app
from tests.test_profile_page import create_profile_app


USER = {
    "id": 7,
    "name": "Asha Rai",
    "email": "asha@example.com",
    "password": generate_password_hash("Secret123"),
    "role": "user",
    "mfa_enabled": 1,
}


class FakeMfaSecurityModel:
    def __init__(self):
        self.codes = []
        self.next_id = 1

    def create_mfa_code(self, user_id, code_hash, expires_at, now=None):
        now = now or utc_now()
        for row in self.codes:
            if row["user_id"] == user_id and row["used_at"] is None:
                row["used_at"] = now
        row = {
            "id": self.next_id,
            "user_id": user_id,
            "code_hash": code_hash,
            "expires_at": expires_at,
            "used_at": None,
            "attempts": 0,
            "created_at": now,
        }
        self.codes.append(row)
        self.next_id += 1
        return row["id"]

    def find_latest_mfa_code(self, user_id):
        for row in reversed(self.codes):
            if row["user_id"] == user_id and row["used_at"] is None:
                return dict(row)
        return None

    def increment_mfa_code_attempts(self, code_id):
        for row in self.codes:
            if row["id"] == code_id:
                row["attempts"] += 1

    def mark_mfa_code_used(self, code_id, now=None):
        now = now or utc_now()
        for row in self.codes:
            if row["id"] == code_id and row["used_at"] is None:
                row["used_at"] = now

    def invalidate_mfa_codes(self, user_id, now=None):
        now = now or utc_now()
        for row in self.codes:
            if row["user_id"] == user_id and row["used_at"] is None:
                row["used_at"] = now


class MfaLoginTests(unittest.TestCase):
    def setUp(self):
        self.app, self.controller = create_auth_test_app()
        self.client = self.app.test_client()
        self.auth_security = FakeMfaSecurityModel()
        self.user_model = MagicMock()
        self.user = dict(USER)
        self.user_model.find_by.return_value = self.user
        self.user_model.find_by_id.return_value = self.user
        self.controller.auth_security_model = self.auth_security
        self.controller.user_model = self.user_model

        email_patcher = patch(
            "app.controllers.auth_controller.send_mfa_code_email",
            return_value=True,
        )
        self.send_mfa_email = email_patcher.start()
        self.addCleanup(email_patcher.stop)

    def log_in(self, remember=False):
        data = {"email": "asha@example.com", "password": "Secret123"}
        if remember:
            data["remember"] = "on"
        return self.client.post("/login", data=data)

    def sent_code(self, call_index=-1):
        return self.send_mfa_email.call_args_list[call_index].args[1]

    def test_user_without_mfa_enabled_skips_the_challenge(self):
        self.user["mfa_enabled"] = 0

        response = self.log_in()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/dashboard")
        self.send_mfa_email.assert_not_called()
        with self.client.session_transaction() as session:
            self.assertEqual(session["user_id"], 7)
            self.assertNotIn("pending_mfa_user_id", session)

    def test_unverified_mfa_user_is_sent_to_verification_before_mfa(self):
        self.user["email_verified"] = 0

        response = self.log_in()

        self.assertEqual(response.status_code, 302)
        self.assertIn("/verify-email", response.headers["Location"])
        self.send_mfa_email.assert_not_called()
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)
            self.assertNotIn("pending_mfa_user_id", session)
            self.assertEqual(session["pending_verify_user_id"], 7)
            self.assertEqual(session["pending_verify_email"], "asha@example.com")

    def test_mfa_login_sends_a_hashed_six_digit_code_and_holds_the_session(self):
        response = self.log_in()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/mfa")
        self.send_mfa_email.assert_called_once()
        recipient, code, expires_minutes = self.send_mfa_email.call_args.args
        self.assertEqual(recipient, "asha@example.com")
        self.assertRegex(code, r"^\d{6}$")
        self.assertEqual(expires_minutes, config.MFA_CODE_EXPIRY_MINUTES)

        self.assertEqual(len(self.auth_security.codes), 1)
        stored = self.auth_security.codes[0]
        self.assertEqual(stored["user_id"], 7)
        self.assertEqual(stored["code_hash"], hash_mfa_code(7, code))
        self.assertNotEqual(stored["code_hash"], code)
        self.assertNotIn(code, stored["code_hash"])
        self.assertGreater(
            stored["expires_at"],
            utc_now() + timedelta(minutes=config.MFA_CODE_EXPIRY_MINUTES - 1),
        )

        with self.client.session_transaction() as session:
            self.assertEqual(session["pending_mfa_user_id"], 7)
            self.assertNotIn("user_id", session)

    def test_mfa_challenge_page_has_working_code_and_resend_forms(self):
        self.log_in()

        response = self.client.get("/mfa")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertNotIn("Demo only", html)
        self.assertNotIn("disabled", html)
        self.assertIn('action="/mfa"', html)
        self.assertIn('method="post"', html)
        self.assertIn('name="csrf_token"', html)
        self.assertIn('name="code"', html)
        self.assertIn("js/mfa.js", html)
        self.assertIn('action="/mfa/resend"', html)
        self.assertIn("Send a new code", html)
        self.assertIn("a***@example.com", html)

    def test_correct_code_completes_login_and_consumes_the_code(self):
        self.log_in()
        code = self.sent_code()

        with self.assertLogs("medilink.auth", level="INFO") as logs:
            response = self.client.post("/mfa", data={"code": code})

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/dashboard")
        with self.client.session_transaction() as session:
            self.assertEqual(session["user_id"], 7)
            self.assertEqual(session["user_name"], "Asha Rai")
            self.assertEqual(session["user_email"], "asha@example.com")
            self.assertEqual(session["role"], "user")
            self.assertIn("last_activity", session)
            self.assertNotIn("pending_mfa_user_id", session)
        self.assertIsNotNone(self.auth_security.codes[0]["used_at"])
        output = "\n".join(logs.output)
        self.assertIn("MFA verification succeeded", output)
        self.assertNotIn(code, output)

    def test_remember_me_carries_over_after_mfa(self):
        self.log_in(remember=True)
        code = self.sent_code()

        response = self.client.post("/mfa", data={"code": code})

        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as session:
            self.assertTrue(session.permanent)
            self.assertEqual(session["user_id"], 7)

    def test_code_cannot_be_reused_to_log_in_again(self):
        self.log_in()
        code = self.sent_code()
        self.client.post("/mfa", data={"code": code})

        with self.client.session_transaction() as session:
            session.clear()
            session["pending_mfa_user_id"] = 7
        replay = self.client.post("/mfa", data={"code": code})

        self.assertEqual(replay.status_code, 400)
        self.assertIn("expired or was already used", replay.get_data(as_text=True))
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)

    def test_wrong_code_is_rejected_and_logged_without_the_code(self):
        self.log_in()

        with self.assertLogs("medilink.auth", level="WARNING") as logs:
            response = self.client.post("/mfa", data={"code": "000000"})

        if self.sent_code() == "000000":
            self.skipTest("random code happened to match")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Incorrect verification code", response.get_data(as_text=True))
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)
            self.assertEqual(session["pending_mfa_user_id"], 7)
        self.assertEqual(self.auth_security.codes[0]["attempts"], 1)
        output = "\n".join(logs.output)
        self.assertIn("MFA verification failed", output)
        self.assertIn("invalid_code", output)

    def test_too_many_wrong_codes_invalidate_the_challenge(self):
        self.log_in()
        wrong = "000000" if self.sent_code() != "000000" else "111111"
        for attempt in range(config.MFA_MAX_ATTEMPTS):
            with self.subTest(attempt=attempt):
                response = self.client.post("/mfa", data={"code": wrong})
                self.assertEqual(response.status_code, 400)

        self.assertIn(
            "Too many incorrect attempts", response.get_data(as_text=True)
        )
        self.assertIsNotNone(self.auth_security.codes[0]["used_at"])

        retry = self.client.post("/mfa", data={"code": self.sent_code()})
        self.assertEqual(retry.status_code, 400)
        self.assertIn("expired or was already used", retry.get_data(as_text=True))
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)

    def test_invalid_code_format_is_rejected_before_lookup(self):
        self.log_in()
        for bad_code in ("", "123", "12345a", "1234567"):
            with self.subTest(code=bad_code):
                response = self.client.post("/mfa", data={"code": bad_code})

                self.assertEqual(response.status_code, 400)
                self.assertIn(
                    "Enter the 6-digit verification code.",
                    response.get_data(as_text=True),
                )
        self.assertEqual(self.auth_security.codes[0]["attempts"], 0)

    def test_expired_code_is_rejected(self):
        self.log_in()
        code = self.sent_code()
        self.auth_security.codes[0]["expires_at"] = utc_now() - timedelta(seconds=1)

        with self.assertLogs("medilink.auth", level="WARNING") as logs:
            response = self.client.post("/mfa", data={"code": code})

        self.assertEqual(response.status_code, 400)
        self.assertIn("verification code has expired", response.get_data(as_text=True))
        self.assertIn("expired_code", "\n".join(logs.output))
        self.assertIsNotNone(self.auth_security.codes[0]["used_at"])
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)

    def test_resend_invalidates_the_old_code_and_sends_a_new_one(self):
        self.log_in()
        old_code = self.sent_code()

        response = self.client.post("/mfa/resend")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("A new verification code has been sent", html)
        self.assertEqual(self.send_mfa_email.call_count, 2)
        self.assertEqual(len(self.auth_security.codes), 2)
        self.assertIsNotNone(self.auth_security.codes[0]["used_at"])
        self.assertIsNone(self.auth_security.codes[1]["used_at"])
        new_code = self.sent_code()

        if old_code != new_code:
            rejected = self.client.post("/mfa", data={"code": old_code})
            self.assertEqual(rejected.status_code, 400)
            self.assertIn(
                "Incorrect verification code", rejected.get_data(as_text=True)
            )

        accepted = self.client.post("/mfa", data={"code": new_code})
        self.assertEqual(accepted.status_code, 302)
        self.assertEqual(accepted.headers["Location"], "/dashboard")

    def test_mfa_and_resend_require_a_pending_login(self):
        for path in ("/mfa", "/mfa/resend"):
            with self.subTest(path=path):
                response = self.client.get(path) if path == "/mfa" else self.client.post(path)
                self.assertEqual(response.status_code, 302)
                self.assertIn("/login", response.headers["Location"])
                self.send_mfa_email.assert_not_called()

    def test_failed_code_delivery_blocks_login_without_creating_a_session(self):
        self.send_mfa_email.side_effect = EmailDeliveryError("smtp down")

        with self.assertLogs("medilink.auth", level="ERROR") as logs:
            response = self.client.post(
                "/login",
                data={"email": "asha@example.com", "password": "Secret123"},
                follow_redirects=True,
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "could not send your verification code",
            response.get_data(as_text=True),
        )
        self.assertIn("MFA code delivery failed", "\n".join(logs.output))
        self.assertIsNotNone(self.auth_security.codes[0]["used_at"])
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)
            self.assertNotIn("pending_mfa_user_id", session)

    def test_failed_resend_reports_an_error_and_keeps_the_challenge(self):
        self.log_in()
        self.send_mfa_email.side_effect = EmailDeliveryError("smtp down")

        response = self.client.post("/mfa/resend")

        self.assertEqual(response.status_code, 503)
        self.assertIn(
            "could not send a new code", response.get_data(as_text=True)
        )
        self.assertIsNotNone(self.auth_security.codes[0]["used_at"])
        with self.client.session_transaction() as session:
            self.assertEqual(session["pending_mfa_user_id"], 7)

    def test_disabled_mfa_user_id_in_pending_session_cannot_verify(self):
        with self.client.session_transaction() as session:
            session["pending_mfa_user_id"] = 7
        self.user["mfa_enabled"] = 0

        response = self.client.get("/mfa")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_unverified_user_id_in_pending_session_cannot_verify(self):
        with self.client.session_transaction() as session:
            session["pending_mfa_user_id"] = 7
        self.user["email_verified"] = 0

        response = self.client.post("/mfa", data={"code": "123456"})

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)


class MfaModelAndSchemaTests(unittest.TestCase):
    def test_schema_adds_mfa_column_and_codes_table(self):
        source = inspect.getsource(schema.create_schema)

        self.assertIn('"mfa_enabled": "TINYINT(1) NOT NULL DEFAULT 0"', source)
        self.assertIn("CREATE TABLE IF NOT EXISTS mfa_codes", source)
        self.assertIn("code_hash CHAR(64) NOT NULL", source)
        self.assertIn("expires_at DATETIME NOT NULL", source)
        self.assertIn("used_at DATETIME NULL", source)
        self.assertIn("attempts INT NOT NULL DEFAULT 0", source)

    def test_mfa_code_hash_includes_the_user_id(self):
        self.assertNotEqual(hash_mfa_code(7, "123456"), hash_mfa_code(8, "123456"))
        self.assertEqual(len(hash_mfa_code(7, "123456")), 64)
        self.assertNotIn("123456", hash_mfa_code(7, "123456"))

    @patch("app.models.auth_security_model.Database")
    def test_creating_a_code_invalidates_old_codes_and_stores_a_hash(
        self, database_class
    ):
        db = database_class.return_value
        db.execute.side_effect = [1, 4]
        now = utc_now()

        from app.models.auth_security_model import AuthSecurityModel

        code_id = AuthSecurityModel().create_mfa_code(
            7, hash_secret("7:123456"), now + timedelta(minutes=10), now=now
        )

        self.assertEqual(code_id, 4)
        invalidate_call, insert_call = db.execute.call_args_list
        self.assertIn("UPDATE mfa_codes SET used_at", invalidate_call.args[0])
        self.assertIn("INSERT INTO mfa_codes", insert_call.args[0])
        self.assertEqual(
            insert_call.args[1],
            (7, hash_secret("7:123456"), now + timedelta(minutes=10), now),
        )
        db.close.assert_called_once()

    @patch("app.models.auth_security_model.Database")
    def test_attempt_increment_and_use_only_touch_unused_codes(
        self, database_class
    ):
        db = database_class.return_value
        from app.models.auth_security_model import AuthSecurityModel

        model = AuthSecurityModel()
        model.increment_mfa_code_attempts(4)
        now = utc_now()
        model.mark_mfa_code_used(4, now=now)

        increment_query, increment_params = db.execute.call_args_list[0].args
        used_query, used_params = db.execute.call_args_list[1].args
        self.assertIn("attempts = attempts + 1", increment_query)
        self.assertEqual(increment_params, (4,))
        self.assertIn("SET used_at=%s", used_query)
        self.assertIn("used_at IS NULL", used_query)
        self.assertEqual(used_params, (now, 4))
        self.assertEqual(db.close.call_count, 2)

    @patch("app.models.user_model.Database")
    def test_set_mfa_enabled_updates_the_user_flag(self, database_class):
        db = database_class.return_value
        model = UserModel()

        model.set_mfa_enabled(7, True)
        model.set_mfa_enabled(7, False)

        first_query, first_params = db.execute.call_args_list[0].args
        second_query, second_params = db.execute.call_args_list[1].args
        self.assertIn("UPDATE users SET mfa_enabled=%s WHERE id=%s", first_query)
        self.assertEqual(first_params, (1, 7))
        self.assertEqual(second_params, (0, 7))
        self.assertEqual(db.close.call_count, 2)


class ProfileMfaSettingsTests(unittest.TestCase):
    def setUp(self):
        self.app, self.controller = create_profile_app()
        self.client = self.app.test_client()
        self.row = {
            "id": 1,
            "name": "Asha Rai",
            "email": "asha@example.com",
            "password": generate_password_hash("Secret123"),
            "role": "user",
            "date_of_birth": None,
            "phone": "+977 9812345678",
            "address": "Lalitpur",
            "allergies": "",
            "mfa_enabled": 0,
        }
        self.controller.user_model = MagicMock()
        self.controller.user_model.find_by_id.return_value = self.row
        self.controller.vault_model = MagicMock()
        self.controller.vault_model.health_profile_for_user.return_value = {}

    def log_in(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

    def test_profile_shows_mfa_disabled_and_an_enable_form(self):
        self.log_in()

        response = self.client.get("/profile")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("Two-step verification (MFA)", html)
        self.assertIn("Disabled", html)
        self.assertIn('action="/profile/mfa"', html)
        self.assertIn('name="mfa_action" value="enable"', html)
        self.assertIn('name="currentPassword"', html)
        self.assertIn("Enable two-step verification", html)
        self.assertIn('name="csrf_token"', html)

    def test_profile_shows_mfa_enabled_and_a_disable_form(self):
        self.log_in()
        self.row["mfa_enabled"] = 1

        response = self.client.get("/profile")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("Enabled", html)
        self.assertIn('name="mfa_action" value="disable"', html)
        self.assertIn("Disable two-step verification", html)

    def test_enabling_mfa_requires_the_current_password(self):
        self.log_in()

        with self.assertLogs("medilink.auth", level="INFO") as logs:
            response = self.client.post(
                "/profile/mfa",
                data={"mfa_action": "enable", "currentPassword": "Secret123"},
            )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/profile", response.headers["Location"])
        self.controller.user_model.set_mfa_enabled.assert_called_once_with(1, True)
        output = "\n".join(logs.output)
        self.assertIn("MFA settings updated", output)
        self.assertIn("enabled=True", output)

    def test_disabling_mfa_works_with_the_current_password(self):
        self.log_in()
        self.row["mfa_enabled"] = 1

        response = self.client.post(
            "/profile/mfa",
            data={"mfa_action": "disable", "currentPassword": "Secret123"},
        )

        self.assertEqual(response.status_code, 302)
        self.controller.user_model.set_mfa_enabled.assert_called_once_with(1, False)

    def test_wrong_or_missing_password_blocks_mfa_changes(self):
        self.log_in()
        for password in ("WrongPass1", ""):
            with self.subTest(password=password):
                with self.assertLogs("medilink.auth", level="WARNING") as logs:
                    response = self.client.post(
                        "/profile/mfa",
                        data={
                            "mfa_action": "enable",
                            "currentPassword": password,
                        },
                    )

                self.assertEqual(response.status_code, 400)
                self.assertIn("Incorrect current password.", response.get_data(as_text=True))
                self.controller.user_model.set_mfa_enabled.assert_not_called()
                self.assertIn("MFA settings blocked", "\n".join(logs.output))

    def test_invalid_mfa_action_is_rejected(self):
        self.log_in()

        response = self.client.post(
            "/profile/mfa",
            data={"mfa_action": "toggle", "currentPassword": "Secret123"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(
            "Choose whether to enable or disable two-step verification.",
            response.get_data(as_text=True),
        )
        self.controller.user_model.set_mfa_enabled.assert_not_called()

    def test_mfa_settings_require_login(self):
        response = self.client.post(
            "/profile/mfa",
            data={"mfa_action": "enable", "currentPassword": "Secret123"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])
        self.controller.user_model.set_mfa_enabled.assert_not_called()


if __name__ == "__main__":
    unittest.main()
