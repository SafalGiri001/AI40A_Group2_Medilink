import unittest
from pathlib import Path
from unittest.mock import patch

import pymysql

from tests.auth_helpers import create_auth_test_app


ROOT = Path(__file__).resolve().parents[1]


class SignupTests(unittest.TestCase):
    def setUp(self):
        self.app, self.auth_controller = create_auth_test_app()
        self.client = self.app.test_client()

    def test_api_register_requires_terms(self):
        with patch("app.controllers.auth_controller.UserModel") as user_model_class:
            response = self.client.post(
                "/api/register",
                json={
                    "fullName": "Asha Rai",
                    "email": "asha@example.com",
                    "password": "Secret123",
                    "confirmPassword": "Secret123",
                },
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("terms", response.get_json()["errors"])
        user_model_class.assert_not_called()

    def test_api_register_rejects_a_string_false_terms_value(self):
        with patch("app.controllers.auth_controller.UserModel") as user_model_class:
            response = self.client.post(
                "/api/register",
                json={
                    "fullName": "Asha Rai",
                    "email": "asha@example.com",
                    "password": "Secret123",
                    "confirmPassword": "Secret123",
                    "terms": "false",
                },
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("terms", response.get_json()["errors"])
        user_model_class.assert_not_called()

    def test_api_register_accepts_a_string_true_terms_value(self):
        with patch(
            "app.controllers.auth_controller.UserModel"
        ) as user_model_class, patch(
            "app.controllers.auth_controller.EmailVerificationModel"
        ) as verification_class, patch(
            "app.controllers.auth_controller.Mailer"
        ) as mailer_class:
            user_model_class.return_value.email_exists.return_value = False
            user_model_class.return_value.save.return_value = 7
            verification_class.return_value.issue_code.return_value = "123456"

            response = self.client.post(
                "/api/register",
                json={
                    "fullName": "Asha Rai",
                    "email": "asha@example.com",
                    "password": "Secret123",
                    "confirmPassword": "Secret123",
                    "terms": "true",
                },
            )

        self.assertEqual(response.status_code, 201)
        user_model_class.return_value.save.assert_called_once_with()
        verification_class.return_value.issue_code.assert_called_once_with(7)
        mailer_class.send_verification_code.assert_called_once_with(
            "asha@example.com", "Asha Rai", "123456"
        )

    def test_api_register_creates_user_when_terms_accepted(self):
        with patch(
            "app.controllers.auth_controller.UserModel"
        ) as user_model_class, patch(
            "app.controllers.auth_controller.EmailVerificationModel"
        ) as verification_class, patch(
            "app.controllers.auth_controller.Mailer"
        ) as mailer_class:
            user_model_class.return_value.email_exists.return_value = False
            user_model_class.return_value.save.return_value = 7
            verification_class.return_value.issue_code.return_value = "123456"

            response = self.client.post(
                "/api/register",
                json={
                    "fullName": "Asha Rai",
                    "email": "asha@example.com",
                    "password": "Secret123",
                    "confirmPassword": "Secret123",
                    "terms": True,
                },
            )

        self.assertEqual(response.status_code, 201)
        user_model_class.assert_called_once_with(
            "Asha Rai",
            "asha@example.com",
            "Secret123",
            role="user",
            email_verified=False,
        )
        user_model_class.return_value.save.assert_called_once_with()
        data = response.get_json()
        self.assertEqual(data["redirect"], "/verify-email")
        self.assertIn("6-digit verification code", data["message"])
        verification_class.return_value.issue_code.assert_called_once_with(7)
        mailer_class.send_verification_code.assert_called_once_with(
            "asha@example.com", "Asha Rai", "123456"
        )
        with self.client.session_transaction() as session:
            self.assertEqual(session["pending_verify_user_id"], 7)
            self.assertEqual(session["pending_verify_email"], "asha@example.com")

    def test_api_register_rejects_overlong_fields(self):
        cases = [
            ("fullName", "A" * 101, "fullName"),
            ("email", f"{'a' * 95}@example.com", "email"),
        ]
        for field, value, error_key in cases:
            with self.subTest(field=field):
                payload = {
                    "fullName": "Asha Rai",
                    "email": "asha@example.com",
                    "password": "Secret123",
                    "confirmPassword": "Secret123",
                    "terms": True,
                }
                payload[field] = value
                with patch(
                    "app.controllers.auth_controller.UserModel"
                ) as user_model_class:
                    response = self.client.post("/api/register", json=payload)

                self.assertEqual(response.status_code, 400)
                self.assertIn(error_key, response.get_json()["errors"])
                user_model_class.assert_not_called()

    def test_signup_rejects_overlong_fields(self):
        response = self.client.post(
            "/signup",
            data={
                "fullName": "A" * 101,
                "email": "asha@example.com",
                "password": "Secret123",
                "confirmPassword": "Secret123",
                "terms": "on",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("Full name must be 100 characters or fewer.", response.get_data(as_text=True))

    def test_api_register_rejects_null_and_non_text_fields(self):
        base = {
            "fullName": "Asha Rai",
            "email": "asha@example.com",
            "password": "Secret123",
            "confirmPassword": "Secret123",
            "terms": True,
        }
        cases = (
            ("fullName", None, "fullName"),
            ("fullName", 123, "fullName"),
            ("email", ["asha@example.com"], "email"),
            ("password", None, "password"),
            ("confirmPassword", 99, "confirmPassword"),
        )
        for field, value, error_key in cases:
            with self.subTest(field=field, value=value):
                payload = dict(base)
                payload[field] = value
                with patch(
                    "app.controllers.auth_controller.UserModel"
                ) as user_model_class:
                    response = self.client.post("/api/register", json=payload)

                self.assertEqual(response.status_code, 400)
                self.assertIn(error_key, response.get_json()["errors"])
                user_model_class.assert_not_called()

    def test_signup_and_api_register_return_conflict_on_email_race(self):
        with patch("app.controllers.auth_controller.UserModel") as user_model_class:
            user_model_class.return_value.email_exists.return_value = False
            user_model_class.return_value.save.side_effect = pymysql.err.IntegrityError(
                1062, "Duplicate entry"
            )
            response = self.client.post(
                "/signup",
                data={
                    "fullName": "Asha Rai",
                    "email": "asha@example.com",
                    "password": "Secret123",
                    "confirmPassword": "Secret123",
                    "terms": "on",
                },
            )

        self.assertEqual(response.status_code, 409)
        self.assertIn(
            "An account with this email already exists.",
            response.get_data(as_text=True),
        )

        with patch("app.controllers.auth_controller.UserModel") as user_model_class:
            user_model_class.return_value.email_exists.return_value = False
            user_model_class.return_value.save.side_effect = pymysql.err.IntegrityError(
                1062, "Duplicate entry"
            )
            response = self.client.post(
                "/api/register",
                json={
                    "fullName": "Asha Rai",
                    "email": "asha@example.com",
                    "password": "Secret123",
                    "confirmPassword": "Secret123",
                    "terms": True,
                },
            )

        self.assertEqual(response.status_code, 409)
        self.assertIn("email", response.get_json()["errors"])

    def test_signup_script_survives_missing_lucide_cdn(self):
        script = (ROOT / "app/static/js/signup.js").read_text(encoding="utf-8")
        template = (ROOT / "app/templates/signup.html").read_text(encoding="utf-8")
        self.assertNotRegex(script, r"(?m)^lucide\.createIcons\(\)")
        self.assertIn("if (window.lucide) {\n  lucide.createIcons();", script)
        self.assertIn(
            "if (window.lucide) {\n      lucide.createIcons({ nodes: [button.firstElementChild] });",
            script,
        )
        self.assertIn("if (window.lucide) {\n      lucide.createIcons();", template)

    def test_signup_form_redirects_to_verify_email(self):
        with patch(
            "app.controllers.auth_controller.UserModel"
        ) as user_model_class, patch(
            "app.controllers.auth_controller.EmailVerificationModel"
        ) as verification_class, patch(
            "app.controllers.auth_controller.Mailer"
        ) as mailer_class:
            user_model_class.return_value.email_exists.return_value = False
            user_model_class.return_value.save.return_value = 7
            verification_class.return_value.issue_code.return_value = "123456"

            response = self.client.post(
                "/signup",
                data={
                    "fullName": "Asha Rai",
                    "email": "asha@example.com",
                    "password": "Secret123",
                    "confirmPassword": "Secret123",
                    "terms": "on",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/verify-email"))
        mailer_class.send_verification_code.assert_called_once_with(
            "asha@example.com", "Asha Rai", "123456"
        )
        with self.client.session_transaction() as session:
            self.assertEqual(session["pending_verify_user_id"], 7)

    def test_api_register_rolls_back_when_the_email_cannot_be_sent(self):
        with patch(
            "app.controllers.auth_controller.UserModel"
        ) as user_model_class, patch(
            "app.controllers.auth_controller.EmailVerificationModel"
        ) as verification_class, patch(
            "app.controllers.auth_controller.Mailer"
        ) as mailer_class:
            user_model_class.return_value.email_exists.return_value = False
            user_model_class.return_value.save.return_value = 7
            verification_class.return_value.issue_code.return_value = "123456"
            mailer_class.send_verification_code.side_effect = RuntimeError("smtp down")

            response = self.client.post(
                "/api/register",
                json={
                    "fullName": "Asha Rai",
                    "email": "asha@example.com",
                    "password": "Secret123",
                    "confirmPassword": "Secret123",
                    "terms": True,
                },
            )

        self.assertEqual(response.status_code, 502)
        self.assertIn("email", response.get_json()["errors"])
        user_model_class.return_value.delete_unverified_account.assert_called_once_with(7)
        with self.client.session_transaction() as session:
            self.assertNotIn("pending_verify_user_id", session)


class VerifyEmailFlowTests(unittest.TestCase):
    def setUp(self):
        self.app, self.auth_controller = create_auth_test_app()
        self.client = self.app.test_client()

    def _set_pending(self, user_id=7, email="asha@example.com"):
        with self.client.session_transaction() as session:
            session["pending_verify_user_id"] = user_id
            session["pending_verify_email"] = email

    def test_verify_page_without_signup_redirects_to_signup(self):
        response = self.client.get("/verify-email")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/signup"))

    def test_verify_page_shows_the_pending_email(self):
        self._set_pending()

        response = self.client.get("/verify-email")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"asha@example.com", response.data)
        self.assertIn(b"Verification code", response.data)

    def test_correct_code_marks_account_verified_and_redirects_to_login(self):
        self._set_pending()
        with patch(
            "app.controllers.auth_controller.EmailVerificationModel"
        ) as verification_class:
            verification_class.return_value.verify.return_value = "ok"

            response = self.client.post("/verify-email", data={"code": "123456"})

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/login"))
        verification_class.return_value.verify.assert_called_once_with(7, "123456")
        with self.client.session_transaction() as session:
            self.assertNotIn("pending_verify_user_id", session)

    def test_wrong_code_shows_an_error_and_keeps_pending_session(self):
        self._set_pending()
        with patch(
            "app.controllers.auth_controller.EmailVerificationModel"
        ) as verification_class:
            verification_class.return_value.verify.return_value = "invalid"

            response = self.client.post("/verify-email", data={"code": "000000"})

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Incorrect code", response.data)
        with self.client.session_transaction() as session:
            self.assertEqual(session["pending_verify_user_id"], 7)

    def test_expired_code_asks_for_a_new_code(self):
        self._set_pending()
        with patch(
            "app.controllers.auth_controller.EmailVerificationModel"
        ) as verification_class:
            verification_class.return_value.verify.return_value = "expired"

            response = self.client.post("/verify-email", data={"code": "123456"})

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"expired", response.data)

    def test_non_numeric_code_is_rejected_before_checking(self):
        self._set_pending()
        with patch(
            "app.controllers.auth_controller.EmailVerificationModel"
        ) as verification_class:
            response = self.client.post("/verify-email", data={"code": "12ab"})

        self.assertEqual(response.status_code, 400)
        self.assertIn(b"6-digit code", response.data)
        verification_class.return_value.verify.assert_not_called()

    def test_resend_issues_and_emails_a_new_code(self):
        self._set_pending()
        self.auth_controller.user_model.find_by = lambda field, value: {
            "id": 7,
            "name": "Asha Rai",
            "email": "asha@example.com",
            "email_verified": 0,
        }
        with patch(
            "app.controllers.auth_controller.EmailVerificationModel"
        ) as verification_class, patch(
            "app.controllers.auth_controller.Mailer"
        ) as mailer_class:
            verification_class.return_value.issue_code.return_value = "654321"

            response = self.client.post("/verify-email/resend")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/verify-email"))
        verification_class.return_value.issue_code.assert_called_once_with(7)
        mailer_class.send_verification_code.assert_called_once_with(
            "asha@example.com", "Asha Rai", "654321"
        )

    def test_resend_for_an_verified_account_redirects_to_login(self):
        self._set_pending()
        self.auth_controller.user_model.find_by = lambda field, value: {
            "id": 7,
            "name": "Asha Rai",
            "email": "asha@example.com",
            "email_verified": 1,
        }
        with patch(
            "app.controllers.auth_controller.EmailVerificationModel"
        ) as verification_class:
            response = self.client.post("/verify-email/resend")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/login"))
        verification_class.return_value.issue_code.assert_not_called()

    def test_resend_without_pending_signup_redirects_to_signup(self):
        with patch(
            "app.controllers.auth_controller.EmailVerificationModel"
        ) as verification_class:
            response = self.client.post("/verify-email/resend")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/signup"))
        verification_class.return_value.issue_code.assert_not_called()

    def test_login_blocks_unverified_account_and_opens_verify_page(self):
        unverified = {
            "id": 7,
            "name": "Asha Rai",
            "email": "asha@example.com",
            "password": "hashed",
            "role": "user",
            "email_verified": 0,
        }
        self.auth_controller.user_model.find_by = lambda field, value: unverified

        with patch(
            "app.controllers.auth_controller.check_password_hash", return_value=True
        ):
            response = self.client.post(
                "/login",
                data={"email": "asha@example.com", "password": "Secret123"},
            )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/verify-email"))
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)
            self.assertEqual(session["pending_verify_user_id"], 7)

    def test_login_allows_verified_account(self):
        verified = {
            "id": 7,
            "name": "Asha Rai",
            "email": "asha@example.com",
            "password": "hashed",
            "role": "user",
            "email_verified": 1,
        }
        self.auth_controller.user_model.find_by = lambda field, value: verified

        with patch(
            "app.controllers.auth_controller.check_password_hash", return_value=True
        ):
            response = self.client.post(
                "/login",
                data={"email": "asha@example.com", "password": "Secret123"},
            )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/dashboard"))
        with self.client.session_transaction() as session:
            self.assertEqual(session["user_id"], 7)


if __name__ == "__main__":
    unittest.main()
