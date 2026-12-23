import re
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from app.security import SESSION_LAST_ACTIVITY_KEY
from tests.auth_helpers import create_auth_test_app


ROOT = Path(__file__).resolve().parents[1]


def verified_user(**overrides):
    user = {
        "id": 3,
        "name": "Asha Rai",
        "email": "asha@example.com",
        "password": "hashed",
        "role": "user",
        "email_verified": 1,
        "profile_photo": "",
    }
    user.update(overrides)
    return user


class LoginPageFlowTests(unittest.TestCase):
    def setUp(self):
        self.app, self.auth_controller = create_auth_test_app()
        self.client = self.app.test_client()

    def test_login_page_renders_form_links_csrf_and_assets(self):
        response = self.client.get("/login")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        for snippet in (
            'id="loginForm" method="post" action="/login"',
            'name="csrf_token"',
            'id="email" name="email"',
            'id="password" name="password"',
            'name="remember"',
            'id="toggle"',
            'href="/forgot-password"',
            'href="/signup"',
            'id="msg" class="error-msg form-error" role="alert"',
            "css/auth.css",
            "js/auth.js",
            "Log in",
        ):
            self.assertIn(snippet, html)

    def test_password_toggle_script_flips_input_type(self):
        script = (ROOT / "app" / "static" / "js" / "auth.js").read_text(
            encoding="utf-8"
        )
        for snippet in (
            'const loginForm = document.getElementById("loginForm");',
            'const pw = document.getElementById("password");',
            'document.getElementById("toggle").onclick',
            'const show = pw.type === "password";',
            'pw.type = show ? "text" : "password";',
        ):
            self.assertIn(snippet, script)

    def test_empty_credentials_show_validation_error_without_lookup(self):
        self.auth_controller.user_model.find_by = Mock()

        for payload in (
            {},
            {"email": "demo@medilink.com"},
            {"password": "Secret123"},
            {"email": "   ", "password": "   "},
        ):
            response = self.client.post("/login", data=payload, follow_redirects=True)

            self.assertEqual(response.status_code, 200)
            self.assertIn(
                "Enter your email and password.", response.get_data(as_text=True)
            )
            with self.client.session_transaction() as session:
                self.assertNotIn("user_id", session)

        self.auth_controller.user_model.find_by.assert_not_called()

    @patch("app.controllers.auth_controller.check_password_hash", return_value=False)
    def test_unknown_email_and_wrong_password_share_generic_error(self, check_hash):
        self.auth_controller.user_model.find_by = lambda field, value: None

        unknown = self.client.post(
            "/login",
            data={"email": "nobody@example.com", "password": "Secret123"},
            follow_redirects=True,
        )
        self.assertEqual(unknown.status_code, 200)
        unknown_html = unknown.get_data(as_text=True)
        self.assertIn("Wrong email or password.", unknown_html)
        self.assertNotIn("No account", unknown_html)
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)

        self.auth_controller.user_model.find_by = lambda field, value: verified_user()

        wrong = self.client.post(
            "/login",
            data={"email": "asha@example.com", "password": "WrongPass1"},
            follow_redirects=True,
        )
        self.assertEqual(wrong.status_code, 200)
        wrong_html = wrong.get_data(as_text=True)
        self.assertIn("Wrong email or password.", wrong_html)
        self.assertNotIn("WrongPass1", wrong_html)
        check_hash.assert_called_once_with("hashed", "WrongPass1")
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)

    @patch("app.controllers.auth_controller.check_password_hash", return_value=True)
    def test_login_email_is_trimmed_and_case_insensitive(self, check_hash):
        calls = []
        self.auth_controller.user_model.find_by = lambda field, value: (
            calls.append((field, value)) or verified_user()
        )

        response = self.client.post(
            "/login",
            data={"email": "  Asha@Example.COM  ", "password": "Secret123"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/dashboard"))
        self.assertEqual(calls, [("email", "asha@example.com")])
        with self.client.session_transaction() as session:
            self.assertEqual(session["user_id"], 3)
            self.assertEqual(session["user_name"], "Asha Rai")
            self.assertEqual(session["user_email"], "asha@example.com")
            self.assertEqual(session["role"], "user")
            self.assertIn(SESSION_LAST_ACTIVITY_KEY, session)

    @patch("app.controllers.auth_controller.check_password_hash", return_value=True)
    def test_successful_login_replaces_stale_session_data(self, check_hash):
        self.auth_controller.user_model.find_by = lambda field, value: verified_user()

        with self.client.session_transaction() as session:
            session["user_id"] = 99
            session["role"] = "admin"
            session["user_name"] = "Old Session"

        response = self.client.post(
            "/login",
            data={"email": "asha@example.com", "password": "Secret123"},
        )

        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as session:
            self.assertEqual(session["user_id"], 3)
            self.assertEqual(session["user_name"], "Asha Rai")
            self.assertEqual(session["role"], "user")

    def test_logout_with_timeout_flag_explains_inactivity(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 3
            session["user_name"] = "Asha Rai"

        with self.assertLogs("medilink.auth", level="INFO") as captured:
            response = self.client.post(
                "/logout",
                data={"timeout": "1"},
                follow_redirects=True,
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "You were logged out after inactivity. Please log in again.",
            response.get_data(as_text=True),
        )
        output = "\n".join(captured.output)
        self.assertIn("Logout user_id=3 timed_out=True", output)
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)

    @patch("app.controllers.auth_controller.check_password_hash", return_value=True)
    def test_login_post_with_csrf_enabled_requires_and_accepts_a_valid_token(
        self, check_hash
    ):
        self.app.config["WTF_CSRF_ENABLED"] = True
        self.auth_controller.user_model.find_by = lambda field, value: verified_user()

        blocked = self.client.post(
            "/login",
            data={"email": "asha@example.com", "password": "Secret123"},
        )
        self.assertEqual(blocked.status_code, 400)
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)

        page = self.client.get("/login")
        token = re.search(
            r'name="csrf_token" value="([^"]+)"', page.get_data(as_text=True)
        ).group(1)
        allowed = self.client.post(
            "/login",
            data={
                "email": "asha@example.com",
                "password": "Secret123",
                "csrf_token": token,
            },
        )

        self.assertEqual(allowed.status_code, 302)
        self.assertTrue(allowed.headers["Location"].endswith("/dashboard"))
        with self.client.session_transaction() as session:
            self.assertEqual(session["user_id"], 3)


if __name__ == "__main__":
    unittest.main()
