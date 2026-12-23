import unittest
from unittest.mock import Mock, patch

from tests.auth_helpers import create_auth_test_app


class PasswordResetFlowTests(unittest.TestCase):
    def setUp(self):
        self.app, self.auth_controller = create_auth_test_app()
        self.client = self.app.test_client()

    def _set_reset_session(self, user_id=7, email="asha@example.com"):
        with self.client.session_transaction() as session:
            session["password_reset_user_id"] = user_id
            session["password_reset_email"] = email

    def _set_verified_reset(self, user_id=7):
        with self.client.session_transaction() as session:
            session["password_reset_verified_user_id"] = user_id

    def test_forgot_page_renders_a_real_form_without_demo_notice(self):
        response = self.client.get("/forgot-password")

        self.assertEqual(response.status_code, 200)
        self.assertNotIn(b"Demo only", response.data)
        self.assertIn(b'name="csrf_token"', response.data)
        self.assertNotIn(b"disabled", response.data)

    def test_forgot_password_sends_reset_code_for_existing_account(self):
        self.auth_controller.user_model.find_by = lambda field, value: {
            "id": 7,
            "name": "Asha Rai",
            "email": "asha@example.com",
        }
        with patch(
            "app.controllers.auth_controller.PasswordResetModel"
        ) as reset_class, patch(
            "app.controllers.auth_controller.Mailer"
        ) as mailer_class:
            reset_class.return_value.issue_code.return_value = "123456"

            response = self.client.post(
                "/forgot-password", data={"email": "Asha@Example.com"}
            )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/reset-code"))
        reset_class.return_value.issue_code.assert_called_once_with(7)
        mailer_class.send_password_reset_code.assert_called_once_with(
            "asha@example.com", "Asha Rai", "123456"
        )
        with self.client.session_transaction() as session:
            self.assertEqual(session["password_reset_user_id"], 7)
            self.assertEqual(session["password_reset_email"], "asha@example.com")

    def test_forgot_password_does_not_reveal_unknown_email(self):
        self.auth_controller.user_model.find_by = lambda field, value: None
        with patch(
            "app.controllers.auth_controller.PasswordResetModel"
        ) as reset_class, patch(
            "app.controllers.auth_controller.Mailer"
        ) as mailer_class:
            response = self.client.post(
                "/forgot-password", data={"email": "ghost@example.com"}
            )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/reset-code"))
        reset_class.return_value.issue_code.assert_not_called()
        mailer_class.send_password_reset_code.assert_not_called()
        with self.client.session_transaction() as session:
            self.assertIsNone(session["password_reset_user_id"])
            self.assertEqual(session["password_reset_email"], "ghost@example.com")

    def test_forgot_password_rejects_invalid_email(self):
        self.auth_controller.user_model.find_by = Mock()
        with patch("app.controllers.auth_controller.PasswordResetModel"):
            response = self.client.post(
                "/forgot-password", data={"email": "not-an-email"}
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Please enter a valid email address.", response.data)
        self.auth_controller.user_model.find_by.assert_not_called()

    def test_forgot_password_send_failure_returns_to_forgot_page(self):
        self.auth_controller.user_model.find_by = lambda field, value: {
            "id": 7,
            "name": "Asha Rai",
            "email": "asha@example.com",
        }
        with patch(
            "app.controllers.auth_controller.PasswordResetModel"
        ) as reset_class, patch(
            "app.controllers.auth_controller.Mailer"
        ) as mailer_class:
            reset_class.return_value.issue_code.return_value = "123456"
            mailer_class.send_password_reset_code.side_effect = RuntimeError(
                "smtp down"
            )

            response = self.client.post(
                "/forgot-password", data={"email": "asha@example.com"}
            )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/forgot-password"))
        with self.client.session_transaction() as session:
            self.assertNotIn("password_reset_email", session)

    def test_reset_code_page_without_session_redirects_to_forgot(self):
        response = self.client.get("/reset-code")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/forgot-password"))

    def test_reset_code_page_shows_the_email(self):
        self._set_reset_session()

        response = self.client.get("/reset-code")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"asha@example.com", response.data)
        self.assertNotIn(b"Demo only", response.data)

    def test_correct_reset_code_opens_reset_password_page(self):
        self._set_reset_session()
        with patch(
            "app.controllers.auth_controller.PasswordResetModel"
        ) as reset_class:
            reset_class.return_value.verify.return_value = "ok"

            response = self.client.post("/reset-code", data={"code": "123456"})

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/reset-password"))
        reset_class.return_value.verify.assert_called_once_with(7, "123456")
        with self.client.session_transaction() as session:
            self.assertEqual(session["password_reset_verified_user_id"], 7)
            self.assertNotIn("password_reset_user_id", session)
            self.assertNotIn("password_reset_email", session)

    def test_wrong_reset_code_shows_error_without_authorizing_reset(self):
        self._set_reset_session()
        with patch(
            "app.controllers.auth_controller.PasswordResetModel"
        ) as reset_class:
            reset_class.return_value.verify.return_value = "invalid"

            response = self.client.post("/reset-code", data={"code": "000000"})

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Incorrect code", response.data)
        with self.client.session_transaction() as session:
            self.assertNotIn("password_reset_verified_user_id", session)

    def test_non_numeric_reset_code_is_rejected_before_checking(self):
        self._set_reset_session()
        with patch(
            "app.controllers.auth_controller.PasswordResetModel"
        ) as reset_class:
            response = self.client.post("/reset-code", data={"code": "12ab"})

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"6-digit code", response.data)
        reset_class.return_value.verify.assert_not_called()

    def test_reset_code_for_unknown_account_is_rejected_without_db_check(self):
        self._set_reset_session(user_id=None, email="ghost@example.com")
        with patch(
            "app.controllers.auth_controller.PasswordResetModel"
        ) as reset_class:
            response = self.client.post("/reset-code", data={"code": "123456"})

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Incorrect code", response.data)
        reset_class.return_value.verify.assert_not_called()

    def test_resend_reset_code_sends_a_new_code(self):
        self._set_reset_session()
        self.auth_controller.user_model.find_by = lambda field, value: {
            "id": 7,
            "name": "Asha Rai",
            "email": "asha@example.com",
        }
        with patch(
            "app.controllers.auth_controller.PasswordResetModel"
        ) as reset_class, patch(
            "app.controllers.auth_controller.Mailer"
        ) as mailer_class:
            reset_class.return_value.issue_code.return_value = "654321"

            response = self.client.post("/reset-code/resend")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/reset-code"))
        reset_class.return_value.issue_code.assert_called_once_with(7)
        mailer_class.send_password_reset_code.assert_called_once_with(
            "asha@example.com", "Asha Rai", "654321"
        )

    def test_resend_reset_code_for_unknown_account_stays_generic(self):
        self._set_reset_session(user_id=None, email="ghost@example.com")
        with patch(
            "app.controllers.auth_controller.PasswordResetModel"
        ) as reset_class, patch(
            "app.controllers.auth_controller.Mailer"
        ) as mailer_class:
            response = self.client.post("/reset-code/resend")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/reset-code"))
        reset_class.return_value.issue_code.assert_not_called()
        mailer_class.send_password_reset_code.assert_not_called()

    def test_resend_reset_code_without_session_redirects_to_forgot(self):
        response = self.client.post("/reset-code/resend")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/forgot-password"))

    def test_reset_password_requires_a_verified_code(self):
        self._set_reset_session()

        get_response = self.client.get("/reset-password")
        self.assertEqual(get_response.status_code, 302)
        self.assertTrue(
            get_response.headers["Location"].endswith("/forgot-password")
        )

        self.auth_controller.user_model.change_password = Mock()
        post_response = self.client.post(
            "/reset-password",
            data={"password": "NewPass123", "confirmPassword": "NewPass123"},
        )
        self.assertEqual(post_response.status_code, 302)
        self.auth_controller.user_model.change_password.assert_not_called()

    def test_reset_password_page_renders_after_code_verified(self):
        self._set_verified_reset()

        response = self.client.get("/reset-password")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Reset your password", response.data)
        self.assertNotIn(b"Demo only", response.data)

    def test_reset_password_updates_password_and_clears_session(self):
        self._set_verified_reset()
        self.auth_controller.user_model.change_password = Mock()

        response = self.client.post(
            "/reset-password",
            data={"password": "NewPass123", "confirmPassword": "NewPass123"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/login"))
        self.auth_controller.user_model.change_password.assert_called_once_with(
            7, "NewPass123"
        )
        with self.client.session_transaction() as session:
            self.assertNotIn("password_reset_verified_user_id", session)
            self.assertNotIn("password_reset_user_id", session)
            self.assertNotIn("password_reset_email", session)

    def test_reset_password_rejects_weak_or_mismatched_passwords(self):
        self._set_verified_reset()
        self.auth_controller.user_model.change_password = Mock()

        weak = self.client.post(
            "/reset-password",
            data={"password": "short", "confirmPassword": "short"},
        )
        self.assertEqual(weak.status_code, 400)
        self.assertIn(b"at least 8 characters", weak.data)

        mismatch = self.client.post(
            "/reset-password",
            data={"password": "NewPass123", "confirmPassword": "OtherPass123"},
        )
        self.assertEqual(mismatch.status_code, 400)
        self.assertIn(b"Passwords do not match.", mismatch.data)

        self.auth_controller.user_model.change_password.assert_not_called()
        with self.client.session_transaction() as session:
            self.assertEqual(session["password_reset_verified_user_id"], 7)


if __name__ == "__main__":
    unittest.main()
