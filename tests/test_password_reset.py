import unittest
from datetime import timedelta
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlparse

from werkzeug.security import generate_password_hash

import config
from app.models.auth_security_model import hash_secret, utc_now
from app.services.email_service import EmailDeliveryError
from tests.auth_helpers import create_auth_test_app


USER = {
    "id": 7,
    "name": "Asha Rai",
    "email": "patient@example.com",
    "password": generate_password_hash("OldPass1!"),
    "role": "user",
}
NEW_PASSWORD = "NewPass1!"


class FakeAuthSecurityModel:
    def __init__(self):
        self.tokens = []
        self.next_id = 1

    def create_password_reset_token(
        self, user_id, token_hash, expires_at, now=None
    ):
        now = now or utc_now()
        for token in self.tokens:
            if token["user_id"] == user_id and token["used_at"] is None:
                token["used_at"] = now
        token = {
            "id": self.next_id,
            "user_id": user_id,
            "token_hash": token_hash,
            "expires_at": expires_at,
            "used_at": None,
            "created_at": now,
        }
        self.tokens.append(token)
        self.next_id += 1
        return token["id"]

    def find_valid_password_reset_token(self, token_hash, now=None):
        now = now or utc_now()
        for token in reversed(self.tokens):
            if (
                token["token_hash"] == token_hash
                and token["used_at"] is None
                and token["expires_at"] > now
            ):
                return dict(token)
        return None

    def consume_password_reset_token(self, token_id, now=None):
        now = now or utc_now()
        for token in self.tokens:
            if token["id"] == token_id and token["used_at"] is None:
                token["used_at"] = now
                return True
        return False

    def invalidate_password_reset_tokens(self, user_id, now=None):
        now = now or utc_now()
        for token in self.tokens:
            if token["user_id"] == user_id and token["used_at"] is None:
                token["used_at"] = now

    def invalidate_mfa_codes(self, user_id, now=None):
        self.invalidated_mfa_user_ids = getattr(
            self, "invalidated_mfa_user_ids", []
        )
        self.invalidated_mfa_user_ids.append(user_id)


class PasswordResetTests(unittest.TestCase):
    def setUp(self):
        self.app, self.controller = create_auth_test_app()
        self.client = self.app.test_client()
        self.auth_security = FakeAuthSecurityModel()
        self.user_model = MagicMock()
        self.user_model.find_by.return_value = dict(USER)
        self.user_model.find_by_id.return_value = dict(USER)
        self.controller.auth_security_model = self.auth_security
        self.controller.user_model = self.user_model

        email_patcher = patch(
            "app.controllers.auth_controller.send_password_reset_email",
            return_value=True,
        )
        self.send_reset_email = email_patcher.start()
        self.addCleanup(email_patcher.stop)

    def request_reset(self, email="patient@example.com"):
        return self.client.post("/forgot-password", data={"email": email})

    def token_from_last_email(self):
        reset_url = self.send_reset_email.call_args.args[1]
        parsed = urlparse(reset_url)
        return parse_qs(parsed.query)["token"][0]

    def submit_reset(self, token, password=NEW_PASSWORD, confirm=None):
        return self.client.post(
            "/reset-password",
            data={
                "token": token,
                "password": password,
                "confirmPassword": password if confirm is None else confirm,
            },
        )

    def test_forgot_page_has_a_working_email_form(self):
        response = self.client.get("/forgot-password")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertNotIn("Demo only", html)
        self.assertIn('method="post"', html)
        self.assertIn('action="/forgot-password"', html)
        self.assertIn('name="email"', html)
        self.assertIn('name="csrf_token"', html)
        self.assertNotIn("disabled", html)

    def test_reset_code_page_redirects_to_forgot_password(self):
        response = self.client.get("/reset-code")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            response.headers["Location"].endswith("/forgot-password")
        )

    def test_invalid_emails_are_rejected_without_looking_up_accounts(self):
        for email in (
            "",
            "   ",
            "nope",
            "a@b",
            "a b@c.com",
            "a" * 95 + "@x.com",
            '"><script>x</script>',
        ):
            with self.subTest(email=email):
                response = self.request_reset(email)

                self.assertEqual(response.status_code, 400)
                html = response.get_data(as_text=True)
                self.assertIn("valid email address", html)
                self.assertNotIn("<script>x</script>", html)
        self.user_model.find_by.assert_not_called()
        self.send_reset_email.assert_not_called()

    def test_known_email_receives_a_reset_link_with_a_hashed_stored_token(self):
        response = self.request_reset("  Patient@Example.com ")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("If an account exists for that email", html)
        self.assertIn("password reset link", html)
        self.assertIn("30 minutes", html)
        self.user_model.find_by.assert_called_once_with(
            "email", "patient@example.com"
        )
        self.send_reset_email.assert_called_once()
        recipient, reset_url, expires_minutes = self.send_reset_email.call_args.args
        self.assertEqual(recipient, "patient@example.com")
        self.assertEqual(expires_minutes, config.PASSWORD_RESET_EXPIRY_MINUTES)
        parsed = urlparse(reset_url)
        self.assertEqual(parsed.path, "/reset-password")
        raw_token = parse_qs(parsed.query)["token"][0]
        self.assertGreaterEqual(len(raw_token), 32)
        self.assertNotIn(raw_token, html)

        self.assertEqual(len(self.auth_security.tokens), 1)
        stored = self.auth_security.tokens[0]
        self.assertEqual(stored["user_id"], 7)
        self.assertEqual(stored["token_hash"], hash_secret(raw_token))
        self.assertNotEqual(stored["token_hash"], raw_token)
        self.assertGreater(
            stored["expires_at"],
            utc_now() + timedelta(minutes=config.PASSWORD_RESET_EXPIRY_MINUTES - 1),
        )
        self.assertLessEqual(
            stored["expires_at"],
            utc_now() + timedelta(minutes=config.PASSWORD_RESET_EXPIRY_MINUTES + 1),
        )

    def test_reset_link_uses_the_public_base_url_when_configured(self):
        with patch.object(config, "PUBLIC_BASE_URL", "https://medilink.test"):
            self.request_reset()

        reset_url = self.send_reset_email.call_args.args[1]
        self.assertTrue(
            reset_url.startswith("https://medilink.test/reset-password?token=")
        )

    def test_unknown_email_gets_the_same_generic_response(self):
        self.user_model.find_by.return_value = None

        response = self.request_reset("nobody@example.com")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("If an account exists for that email", html)
        self.send_reset_email.assert_not_called()
        self.assertEqual(self.auth_security.tokens, [])

    def test_new_request_invalidates_the_previous_reset_link(self):
        self.request_reset()
        first_token = self.token_from_last_email()
        self.request_reset()
        second_token = self.token_from_last_email()

        self.assertNotEqual(first_token, second_token)
        self.assertEqual(
            self.client.get(f"/reset-password?token={first_token}").status_code, 400
        )
        self.assertEqual(
            self.client.get(f"/reset-password?token={second_token}").status_code, 200
        )

    def test_email_delivery_failure_still_gives_a_generic_response(self):
        self.send_reset_email.side_effect = EmailDeliveryError("smtp down")

        with self.assertLogs("medilink.auth", level="WARNING") as logs:
            response = self.request_reset()

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "If an account exists for that email",
            response.get_data(as_text=True),
        )
        self.assertIn("could not be delivered", "\n".join(logs.output))

    def test_valid_reset_link_opens_a_real_password_form(self):
        self.request_reset()
        token = self.token_from_last_email()

        response = self.client.get(f"/reset-password?token={token}")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertNotIn("Demo only", html)
        self.assertIn('method="post"', html)
        self.assertIn('name="csrf_token"', html)
        self.assertIn('name="token"', html)
        self.assertIn(f'value="{token}"', html)
        self.assertIn('name="password"', html)
        self.assertIn('name="confirmPassword"', html)
        self.assertIn("js/reset-password.js", html)
        self.assertNotIn("disabled", html)

    def test_missing_invalid_and_expired_links_are_rejected(self):
        self.assertEqual(self.client.get("/reset-password").status_code, 400)
        self.assertEqual(
            self.client.get("/reset-password?token=not-a-real-token").status_code,
            400,
        )

        self.request_reset()
        token = self.token_from_last_email()
        self.auth_security.tokens[0]["expires_at"] = utc_now() - timedelta(seconds=1)

        response = self.client.get(f"/reset-password?token={token}")

        self.assertEqual(response.status_code, 400)
        html = response.get_data(as_text=True)
        self.assertIn("invalid or has expired", html)

    def test_expired_link_cannot_change_the_password(self):
        self.request_reset()
        token = self.token_from_last_email()
        self.auth_security.tokens[0]["expires_at"] = utc_now() - timedelta(seconds=1)

        response = self.submit_reset(token)

        self.assertEqual(response.status_code, 400)
        self.assertIn("invalid or has expired", response.get_data(as_text=True))
        self.user_model.change_password.assert_not_called()

    def test_weak_or_mismatched_new_passwords_are_rejected(self):
        self.request_reset()
        token = self.token_from_last_email()
        cases = {
            "Aa1!": b"at least 8 characters",
            "lowercase1!": b"one uppercase letter",
            "UPPERCASE1!": b"one lowercase letter",
            "NoNumber!": b"one number",
            "NoSpecial1": b"one special character",
        }
        for password, message in cases.items():
            with self.subTest(password=password):
                response = self.submit_reset(token, password)

                self.assertEqual(response.status_code, 400)
                self.assertIn(message, response.data)
                self.assertIn(b'name="token"', response.data)

        mismatch = self.submit_reset(token, confirm="Different1!")
        self.assertEqual(mismatch.status_code, 400)
        self.assertIn(b"Passwords do not match", mismatch.data)
        self.user_model.change_password.assert_not_called()
        self.assertIsNone(self.auth_security.tokens[0]["used_at"])

    def test_new_password_must_differ_from_the_old_password(self):
        self.request_reset()
        token = self.token_from_last_email()

        response = self.submit_reset(token, password="OldPass1!")

        self.assertEqual(response.status_code, 400)
        self.assertIn(
            "New password must be different from your current password.",
            response.get_data(as_text=True),
        )
        self.user_model.change_password.assert_not_called()
        self.assertIsNone(self.auth_security.tokens[0]["used_at"])

    def test_successful_reset_saves_once_consumes_the_link_and_confirms(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 7
        self.request_reset()
        token = self.token_from_last_email()

        response = self.submit_reset(token)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/login?reset=success")
        self.user_model.change_password.assert_called_once_with(7, NEW_PASSWORD)
        self.assertIsNotNone(self.auth_security.tokens[0]["used_at"])
        self.assertEqual(self.auth_security.invalidated_mfa_user_ids, [7])
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)

        confirmation = self.client.get(response.headers["Location"])
        html = confirmation.get_data(as_text=True)
        self.assertIn("Password reset successful", html)
        self.assertIn("Your password has been reset", html)
        self.assertIn("alert success", html)

        replay = self.submit_reset(token, password="AnotherPass2!")
        self.assertEqual(replay.status_code, 400)
        self.user_model.change_password.assert_called_once()

    def test_login_page_only_confirms_after_a_successful_reset(self):
        response = self.client.get("/login")

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("Password reset successful", response.get_data(as_text=True))

    def test_invalid_token_post_is_blocked_and_logged(self):
        with self.assertLogs("medilink.auth", level="WARNING") as logs:
            response = self.submit_reset("forged-token")

        self.assertEqual(response.status_code, 400)
        self.assertIn("invalid or has expired", response.get_data(as_text=True))
        self.assertIn("invalid_or_expired_token", "\n".join(logs.output))
        self.user_model.change_password.assert_not_called()

    def test_concurrent_token_use_does_not_change_the_password(self):
        self.request_reset()
        token = self.token_from_last_email()
        self.auth_security.consume_password_reset_token = MagicMock(
            return_value=False
        )

        with self.assertLogs("medilink.auth", level="WARNING") as logs:
            response = self.submit_reset(token)

        self.assertEqual(response.status_code, 400)
        self.assertIn("invalid or has expired", response.get_data(as_text=True))
        self.assertIn("invalid_or_expired_token", "\n".join(logs.output))
        self.user_model.change_password.assert_not_called()


if __name__ == "__main__":
    unittest.main()
