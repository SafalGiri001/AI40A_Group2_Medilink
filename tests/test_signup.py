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
        with patch("app.controllers.auth_controller.UserModel") as user_model_class:
            user_model_class.return_value.email_exists.return_value = False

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

    def test_api_register_creates_user_when_terms_accepted(self):
        with patch("app.controllers.auth_controller.UserModel") as user_model_class:
            user_model_class.return_value.email_exists.return_value = False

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
        user_model_class.return_value.save.assert_called_once_with()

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


if __name__ == "__main__":
    unittest.main()
