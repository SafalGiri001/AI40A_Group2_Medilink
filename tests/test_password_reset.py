import unittest
from unittest.mock import patch

from app.controllers.auth_controller import (
    PASSWORD_RESET_KEY,
)
from tests.test_owned_routes import create_owned_routes_app

USER = {"id": 7, "email": "patient@example.com"}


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


if __name__ == "__main__":
    unittest.main()
