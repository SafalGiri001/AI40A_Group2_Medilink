import time
import unittest
from unittest.mock import patch

from werkzeug.security import check_password_hash

from app.controllers.auth_controller import (
    PASSWORD_RESET_KEY,
    PASSWORD_RESET_WINDOW,
)
from app.models.user_model import UserModel
from tests.test_owned_routes import create_owned_routes_app

USER = {"id": 7, "email": "patient@example.com"}
NEW_PASSWORD = "NewPass1!"


class PasswordResetTests(unittest.TestCase):
    def setUp(self):
        self.app, self.controller = create_owned_routes_app()
        self.client = self.app.test_client()
        patcher = patch.object(self.controller, "user_model")
        self.user_model = patcher.start()
        self.addCleanup(patcher.stop)
        self.user_model.find_by.return_value = USER

    def start_reset(self, email="patient@example.com"):
        return self.client.post("/forgot-password", data={"email": email})

    def set_reset(self, **reset):
        with self.client.session_transaction() as session:
            session[PASSWORD_RESET_KEY] = reset

    def verify(self, age=0):
        self.set_reset(email=USER["email"], verified_at=int(time.time()) - age)

    def submit(self, password=NEW_PASSWORD, confirm=None):
        return self.client.post(
            "/reset-password",
            data={
                "password": password,
                "confirmPassword": password if confirm is None else confirm,
            },
        )

    # Step 1: email

    def test_forgot_page_has_a_working_form(self):
        html = self.client.get("/forgot-password").get_data(as_text=True)

        self.assertIn('method="post"', html)
        self.assertIn('name="email"', html)
        self.assertIn('name="csrf_token"', html)
        self.assertNotIn("Demo only", html)

    def test_invalid_emails_are_rejected(self):
        for email in ("", "   ", "nope", "a@b", "a b@c.com", "a" * 95 + "@x.com"):
            with self.subTest(email=email):
                response = self.start_reset(email)

                self.assertEqual(response.status_code, 400)
                self.assertIn(b"valid email address", response.data)
        self.user_model.find_by.assert_not_called()

    def test_rejected_email_is_escaped(self):
        response = self.start_reset('"><script>x</script>')

        self.assertNotIn(b"<script>x</script>", response.data)

    def test_known_email_starts_the_code_step(self):
        with patch.object(self.controller, "send_reset_code") as send:
            response = self.start_reset("  Patient@Example.com ")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/reset-code"))
        send.assert_called_once_with(USER)
        with self.client.session_transaction() as session:
            self.assertEqual(
                session[PASSWORD_RESET_KEY], {"email": "patient@example.com"}
            )

    def test_unknown_email_gets_the_same_response_without_a_code(self):
        known = self.start_reset()
        self.user_model.find_by.return_value = None
        with patch.object(self.controller, "send_reset_code") as send:
            unknown = self.start_reset("nobody@example.com")

        send.assert_not_called()
        self.assertEqual(unknown.status_code, known.status_code)
        self.assertEqual(unknown.headers["Location"], known.headers["Location"])

    # Connection to the code step

    def test_mark_verified_needs_a_started_reset(self):
        with self.app.test_request_context("/reset-code"):
            self.assertFalse(self.controller.mark_reset_code_verified())
            self.assertIsNone(self.controller._verified_reset_email())

    def test_mark_verified_unlocks_the_email_from_step_one(self):
        with self.app.test_request_context("/reset-code") as context:
            context.session[PASSWORD_RESET_KEY] = {"email": USER["email"]}

            self.assertEqual(self.controller.pending_reset_email(), USER["email"])
            self.assertTrue(self.controller.mark_reset_code_verified())
            self.assertEqual(self.controller._verified_reset_email(), USER["email"])

    # Step 3: new password

    def test_new_password_is_blocked_without_a_verified_code(self):
        self.start_reset()

        for response in (self.client.get("/reset-password"), self.submit()):
            self.assertEqual(response.status_code, 302)
            self.assertTrue(response.headers["Location"].endswith("/forgot-password"))
        self.user_model.change_password.assert_not_called()

    def test_entering_another_email_discards_the_verification(self):
        self.verify()
        self.start_reset("victim@example.com")

        self.assertEqual(self.submit().status_code, 302)
        self.user_model.change_password.assert_not_called()

    def test_verification_expires(self):
        self.verify(age=PASSWORD_RESET_WINDOW + 5)

        self.assertEqual(self.submit().status_code, 302)
        self.user_model.change_password.assert_not_called()

    def test_weak_or_mismatched_passwords_are_rejected(self):
        cases = {
            "Aa1!": b"at least 8 characters",
            "lowercase1!": b"one uppercase letter",
            "UPPERCASE1!": b"one lowercase letter",
            "NoNumber!": b"one number",
            "NoSpecial1": b"one special character",
        }
        self.verify()
        for password, message in cases.items():
            with self.subTest(password=password):
                response = self.submit(password)
                self.assertEqual(response.status_code, 400)
                self.assertIn(message, response.data)

        response = self.submit(confirm="Different1!")
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Passwords do not match", response.data)
        self.user_model.change_password.assert_not_called()

    def test_valid_password_is_saved_once_and_ends_the_reset(self):
        self.verify()
        response = self.submit()

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/login"))
        self.user_model.change_password.assert_called_once_with(7, NEW_PASSWORD)

        self.submit("Another1!")
        self.user_model.change_password.assert_called_once()

    @patch("app.models.user_model.Database")
    def test_model_stores_a_hash_not_the_password(self, database):
        UserModel().change_password(7, NEW_PASSWORD)

        query, (stored, user_id) = database.return_value.execute.call_args.args
        self.assertIn("WHERE id = %s", query)
        self.assertEqual(user_id, 7)
        self.assertNotEqual(stored, NEW_PASSWORD)
        self.assertTrue(check_password_hash(stored, NEW_PASSWORD))


if __name__ == "__main__":
    unittest.main()
