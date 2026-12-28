import re
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import config
from app import too_many_requests
from app.controllers.feedback_controller import FeedbackController
from app.controllers.pages_controller import PagesController
from app.controllers.profile_controller import ProfileController
from app.models.user_model import UserModel
from app.security import register_session_timeout
from tests.auth_helpers import create_auth_test_app


ROOT = Path(__file__).resolve().parents[1]


class PasswordStorageTests(unittest.TestCase):
    @patch("app.models.user_model.Database")
    def test_signup_stores_a_salted_hash_not_the_plain_password(self, database_cls):
        database_cls.return_value.execute.side_effect = [7, 1]
        user = UserModel("Asha Rai", "asha@example.com", "Secret123", role="user")
        user.save()

        query, params = database_cls.return_value.execute.call_args_list[0].args
        name, email, stored_password, role, email_verified = params
        self.assertIn("INSERT INTO users", query)
        self.assertEqual((name, email, role), ("Asha Rai", "asha@example.com", "user"))
        self.assertEqual(email_verified, 1)
        self.assertNotEqual(stored_password, "Secret123")
        self.assertTrue(stored_password.startswith(("scrypt:", "pbkdf2:")))
        self.assertTrue(user.check_password("Secret123"))
        self.assertFalse(user.check_password("WrongPass1"))

    def test_plain_password_is_not_kept_on_the_user_object(self):
        user = UserModel("Asha Rai", "asha@example.com", "Secret123")
        self.assertNotIn("Secret123", vars(user).values())


class SessionTimeoutTests(unittest.TestCase):
    def setUp(self):
        self.app, self.auth_controller = create_auth_test_app()
        register_session_timeout(self.app)
        self.client = self.app.test_client()

    def _log_in_at(self, last_activity):
        with self.client.session_transaction() as session:
            session["user_id"] = 9
            session["user_name"] = "Asha Rai"
            session["last_activity"] = last_activity

    def test_idle_session_is_cleared_and_redirected_to_login(self):
        timeout_seconds = config.SESSION_TIMEOUT_MINUTES * 60
        self._log_in_at(int(time.time()) - timeout_seconds - 5)

        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)

    def test_idle_api_session_gets_a_json_401(self):
        timeout_seconds = config.SESSION_TIMEOUT_MINUTES * 60
        self._log_in_at(int(time.time()) - timeout_seconds - 5)

        response = self.client.get("/api/doctors/search")

        self.assertEqual(response.status_code, 401)
        self.assertIn("expired", response.get_json()["error"])
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)

    def test_activity_extends_the_session(self):
        stale = int(time.time()) - 60
        self._log_in_at(stale)

        response = self.client.get("/feedback")

        self.assertEqual(response.status_code, 200)
        with self.client.session_transaction() as session:
            self.assertGreater(session["last_activity"], stale)

    def test_logout_after_client_timeout_explains_the_logout(self):
        self._log_in_at(int(time.time()))

        response = self.client.post("/logout", data={"timeout": "1"})

        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as session:
            flashes = session.get("_flashes", [])
        self.assertTrue(any("inactivity" in message for _, message in flashes))

    @patch("app.controllers.dashboard_controller.DoctorModel.appointments_for", return_value=[])
    @patch("app.controllers.dashboard_controller.PrescriptionModel.active_for_user", return_value=[])
    @patch("app.controllers.dashboard_controller.VaultModel.records_for_user", return_value=[])
    def test_authenticated_pages_load_the_client_timeout_script(
        self, records, prescriptions, appointments
    ):
        self._log_in_at(int(time.time()))

        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("js/session-timeout.js", html)
        self.assertIn("MEDILINK_SESSION_TIMEOUT", html)
        script = (ROOT / "app" / "static" / "js" / "session-timeout.js").read_text(
            encoding="utf-8"
        )
        self.assertIn("logoutForInactivity", script)
        self.assertIn("MEDILINK_LOGOUT_URL", script)

    def test_anonymous_pages_do_not_load_the_timeout_script(self):
        response = self.client.get("/login")

        self.assertNotIn("js/session-timeout.js", response.get_data(as_text=True))


class UnauthorizedAccessLoggingTests(unittest.TestCase):
    def setUp(self):
        self.app, self.auth_controller = create_auth_test_app()
        self.client = self.app.test_client()

    def test_failed_login_is_blocked_and_logged_without_the_password(self):
        self.auth_controller.user_model.find_by = lambda field, value: None

        with self.assertLogs("medilink.auth", level="WARNING") as captured:
            response = self.client.post(
                "/login",
                data={"email": "nobody@example.com", "password": "Secret123"},
            )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)
        output = "\n".join(captured.output)
        self.assertIn("Blocked login attempt", output)
        self.assertIn("unknown_account", output)
        self.assertNotIn("Secret123", output)

    def test_wrong_password_is_blocked_and_logged(self):
        self.auth_controller.user_model.find_by = lambda field, value: {
            "id": 3,
            "name": "Asha Rai",
            "email": "asha@example.com",
            "password": "hashed",
            "role": "user",
        }

        with patch(
            "app.controllers.auth_controller.check_password_hash", return_value=False
        ), self.assertLogs("medilink.auth", level="WARNING") as captured:
            response = self.client.post(
                "/login",
                data={"email": "asha@example.com", "password": "WrongPass1"},
            )

        self.assertEqual(response.status_code, 302)
        self.assertIn("bad_password", "\n".join(captured.output))
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)

    def test_rate_limited_requests_are_logged(self):
        with self.app.test_request_context(
            "/login", method="POST", environ_base={"REMOTE_ADDR": "203.0.113.5"}
        ), self.assertLogs("medilink.auth", level="WARNING") as captured:
            response, status = too_many_requests(None)

        self.assertEqual(status, 429)
        output = "\n".join(captured.output)
        self.assertIn("reason=rate_limit", output)
        self.assertIn("203.0.113.5", output)

    def test_non_admin_access_to_admin_portal_is_blocked_and_logged(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 2
            session["role"] = "user"

        with self.assertLogs("medilink.auth", level="WARNING") as captured:
            response = self.client.get("/admin/users")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/dashboard", response.headers["Location"])
        self.assertIn("admin_role_required", "\n".join(captured.output))

    def test_anonymous_protected_route_access_is_logged(self):
        with self.assertLogs("medilink.auth", level="WARNING") as captured:
            response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 302)
        self.assertIn("not_signed_in", "\n".join(captured.output))


class SecurityHeaderAndRateLimitTests(unittest.TestCase):
    def setUp(self):
        self.app, self.auth_controller = create_auth_test_app()
        self.client = self.app.test_client()

    def test_security_headers_are_added_to_responses(self):
        response = self.client.get("/login")

        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(
            response.headers["Referrer-Policy"], "strict-origin-when-cross-origin"
        )
        policy = response.headers["Content-Security-Policy"]
        self.assertIn("default-src 'self'", policy)
        self.assertIn("frame-ancestors 'none'", policy)
        self.assertIn("object-src 'none'", policy)
        self.assertNotIn("unsafe-inline", policy)
        nonce = re.search(r"'nonce-([^']+)'", policy)
        self.assertIsNotNone(nonce)
        self.assertIn(f'nonce="{nonce.group(1)}"', response.get_data(as_text=True))

    def test_templates_use_nonces_for_inline_scripts_and_no_inline_handlers(self):
        templates = ROOT / "app" / "templates"
        for path in sorted(templates.rglob("*.html")):
            text = path.read_text(encoding="utf-8")
            for tag in re.findall(r"<script(?![^>]*\bsrc=)[^>]*>", text, re.I):
                self.assertIn("nonce=", tag, f"{path.name}: {tag}")
            self.assertNotRegex(
                text,
                r"\son(?:click|error|load|submit|change|input)\s*=",
                f"{path.name} contains an inline event handler",
            )
        doctor_profile = (
            ROOT / "app" / "static" / "js" / "doctor-profile.js"
        ).read_text(encoding="utf-8")
        self.assertNotIn('onerror="', doctor_profile)
        calendar_js = (
            ROOT / "app" / "static" / "js" / "calendar.js"
        ).read_text(encoding="utf-8")
        self.assertNotIn('style="', calendar_js)
        self.assertIn("applyWeekLayout()", calendar_js)

    def test_rate_limit_handler_returns_json_for_api_requests(self):
        with self.app.test_request_context(
            "/api/register",
            method="POST",
            headers={"Accept": "application/json"},
        ):
            response, status = too_many_requests(None)

        self.assertEqual(status, 429)
        self.assertIn("rate_limit", response.get_json()["errors"])

    def test_rate_limit_handler_keeps_login_page_for_browser_posts(self):
        with self.app.test_request_context("/login", method="POST"):
            response, status = too_many_requests(None)

        self.assertEqual(status, 429)
        html = (
            response
            if isinstance(response, str)
            else response.get_data(as_text=True)
        )
        self.assertIn("Too many login attempts", html)

    def test_sensitive_profile_and_feedback_posts_are_rate_limited(self):
        for method in (
            ProfileController.update_mfa,
            PagesController.submit_feedback,
            FeedbackController.feedback,
        ):
            with self.subTest(method=method.__name__):
                self.assertTrue(
                    hasattr(method, "__wrapper-limiter-instance")
                )


if __name__ == "__main__":
    unittest.main()
