import unittest
from datetime import datetime as real_datetime
from datetime import timedelta
from email.utils import parsedate_to_datetime
from unittest.mock import patch

import config
from tests.auth_helpers import create_auth_test_app


class LoginTests(unittest.TestCase):
    def setUp(self):
        self.app, self.auth_controller = create_auth_test_app()
        self.client = self.app.test_client()

    def test_login_respects_remember_me_checkbox(self):
        user = {
            "id": 3,
            "name": "Asha Rai",
            "email": "asha@example.com",
            "password": "hashed",
            "role": "user",
        }
        self.auth_controller.user_model.find_by = lambda field, value: user

        with patch(
            "app.controllers.auth_controller.check_password_hash", return_value=True
        ):
            response = self.client.post(
                "/login",
                data={
                    "email": "asha@example.com",
                    "password": "Secret123",
                    "remember": "on",
                },
            )

        self.assertEqual(response.status_code, 302)
        cookie = self._session_cookie(response)
        expires = self._cookie_expiry(cookie)
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Lax", cookie)
        self.assertIsNotNone(expires)
        remaining = expires - real_datetime.now(expires.tzinfo)
        self.assertGreater(remaining, timedelta(days=config.REMEMBER_SESSION_DAYS - 1))
        with self.client.session_transaction() as session:
            self.assertTrue(session.permanent)
            self.assertEqual(session["user_id"], 3)

        self.client.post("/logout")
        with patch(
            "app.controllers.auth_controller.check_password_hash", return_value=True
        ):
            response = self.client.post(
                "/login",
                data={"email": "asha@example.com", "password": "Secret123"},
            )

        self.assertEqual(response.status_code, 302)
        cookie = self._session_cookie(response)
        self.assertIsNotNone(cookie)
        self.assertNotIn("Expires=", cookie)
        with self.client.session_transaction() as session:
            self.assertFalse(session.permanent)

    @staticmethod
    def _session_cookie(response):
        for header in response.headers.getlist("Set-Cookie"):
            if header.startswith("session="):
                return header
        return None

    @staticmethod
    def _cookie_expiry(cookie):
        for part in cookie.split(";"):
            part = part.strip()
            if part.startswith("Expires="):
                return parsedate_to_datetime(part[len("Expires="):])
        return None

    def test_user_login_redirects_to_dashboard(self):
        user = {
            "id": 3,
            "name": "Asha Rai",
            "email": "asha@example.com",
            "password": "hashed",
            "role": "user",
        }
        self.auth_controller.user_model.find_by = lambda field, value: user

        with patch(
            "app.controllers.auth_controller.check_password_hash", return_value=True
        ):
            response = self.client.post(
                "/login",
                data={"email": "asha@example.com", "password": "Secret123"},
            )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/dashboard"))

    def test_admin_login_redirects_to_admin_portal(self):
        admin = {
            "id": 1,
            "name": "Safal Giri",
            "email": "admin@example.com",
            "password": "hashed",
            "role": "admin",
        }
        self.auth_controller.user_model.find_by = lambda field, value: admin

        with patch(
            "app.controllers.auth_controller.check_password_hash", return_value=True
        ):
            response = self.client.post(
                "/login",
                data={"email": "admin@example.com", "password": "Secret123"},
            )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/admin"))
        with self.client.session_transaction() as session:
            self.assertEqual(session["role"], "admin")
            self.assertEqual(session["user_id"], 1)

    def test_logout_requires_post_and_clears_the_session(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 3

        response = self.client.get("/logout")

        self.assertEqual(response.status_code, 405)
        with self.client.session_transaction() as session:
            self.assertEqual(session["user_id"], 3)

        response = self.client.post("/logout")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)

    def test_demo_auth_pages_are_marked_demo_only(self):
        for path in (
            "/forgot-password",
            "/mfa",
            "/reset-code",
            "/reset-password",
        ):
            with self.subTest(path=path):
                response = self.client.get(path)

                self.assertEqual(response.status_code, 200)
                self.assertIn(b"Demo only", response.data)


if __name__ == "__main__":
    unittest.main()
