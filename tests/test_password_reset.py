import re
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from flask import Blueprint, Flask
from werkzeug.security import check_password_hash, generate_password_hash

import config
from app.extensions import csrf, limiter
from app.routes.auth_routes import AuthRoutes
from app.utils import mailer


ROOT = Path(__file__).resolve().parents[1]

USER = {"id": 7, "name": "Sita", "email": "sita@example.com"}
STRONG_PASSWORD = "Strong1!"


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)
    for rule, endpoint in routes:
        bp.add_url_rule(rule, endpoint, lambda: "")
    return bp


def create_auth_app():
    app = Flask(
        "medilink-password-reset-tests",
        template_folder=str(ROOT / "app" / "templates"),
        static_folder=str(ROOT / "app" / "static"),
    )
    app.secret_key = "test-secret"
    app.config["WTF_CSRF_ENABLED"] = False
    app.config["RATELIMIT_ENABLED"] = False
    csrf.init_app(app)
    limiter.init_app(app)

    app.register_blueprint(
        _stub_blueprint(
            "pages",
            [
                ("/", "home"),
                ("/about", "about"),
                ("/privacy-policy", "privacy"),
                ("/terms-of-use", "terms"),
            ],
        )
    )
    app.register_blueprint(_stub_blueprint("dashboard", [("/dashboard", "dashboard")]))

    auth_routes = AuthRoutes()
    auth_routes.register()
    app.register_blueprint(auth_routes.bp)
    return app, auth_routes.controller


class PasswordResetTests(unittest.TestCase):
    def setUp(self):
        self.app, self.controller = create_auth_app()
        self.client = self.app.test_client()
        self.controller.user_model = MagicMock()
        self.controller.reset_model = MagicMock()
        self.controller.user_model.find_by.return_value = USER

    def _set_session(self, **values):
        with self.client.session_transaction() as sess:
            sess.update(values)

    def _grant_reset(self, user_id=7):
        self._set_session(
            reset_email=USER["email"],
            password_reset_user_id=user_id,
            password_reset_expires=time.time() + 600,
        )

    # Forgot password

    def test_forgot_password_emails_code_and_stores_only_its_hash(self):
        with patch("app.controllers.auth_controller.mailer.send_email") as send_email:
            res = self.client.post(
                "/api/forgot-password", json={"email": "Sita@Example.com"}
            )

        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["redirect"], "/reset-code")
        send_email.assert_called_once()

        to_email, subject, body = send_email.call_args.args
        self.assertEqual(to_email, "sita@example.com")
        self.assertIn("reset code", subject.lower())

        code = re.search(r"\b\d{6}\b", body).group(0)
        user_id, code_hash, ttl = self.controller.reset_model.issue_code.call_args.args
        self.assertEqual(user_id, USER["id"])
        self.assertEqual(ttl, config.RESET_CODE_TTL_MINUTES)
        self.assertNotEqual(code_hash, code)
        self.assertTrue(check_password_hash(code_hash, code))

        with self.client.session_transaction() as sess:
            self.assertEqual(sess["reset_email"], "sita@example.com")

    def test_forgot_password_does_not_reveal_unknown_email(self):
        self.controller.user_model.find_by.return_value = None

        with patch("app.controllers.auth_controller.mailer.send_email") as send_email:
            res = self.client.post(
                "/api/forgot-password", json={"email": "nobody@example.com"}
            )

        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["redirect"], "/reset-code")
        send_email.assert_not_called()
        self.controller.reset_model.issue_code.assert_not_called()

    def test_forgot_password_rejects_invalid_email(self):
        res = self.client.post("/api/forgot-password", json={"email": "not-an-email"})

        self.assertEqual(res.status_code, 400)
        self.assertIn("email", res.get_json()["errors"])
        self.controller.user_model.find_by.assert_not_called()

    def test_forgot_password_reports_missing_smtp_config(self):
        with patch(
            "app.controllers.auth_controller.mailer.send_email",
            side_effect=mailer.MailNotConfigured("missing"),
        ):
            res = self.client.post(
                "/api/forgot-password", json={"email": USER["email"]}
            )

        self.assertEqual(res.status_code, 503)
        self.assertIn("SMTP", res.get_json()["errors"]["email"])

    def test_forgot_password_handles_smtp_failure(self):
        with patch(
            "app.controllers.auth_controller.mailer.send_email",
            side_effect=OSError("connection refused"),
        ):
            res = self.client.post(
                "/api/forgot-password", json={"email": USER["email"]}
            )

        self.assertEqual(res.status_code, 503)
        self.assertIn("Could not send", res.get_json()["errors"]["email"])

    def test_resend_requires_email_in_session(self):
        res = self.client.post("/api/resend-reset-code")

        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.get_json()["redirect"], "/forgot-password")

    def test_resend_sends_a_new_code(self):
        self._set_session(reset_email=USER["email"])

        with patch("app.controllers.auth_controller.mailer.send_email") as send_email:
            res = self.client.post("/api/resend-reset-code")

        self.assertEqual(res.status_code, 200)
        send_email.assert_called_once()
        self.controller.reset_model.issue_code.assert_called_once()

    # Verify code

    def test_verify_code_marks_it_used_and_grants_reset(self):
        self._set_session(reset_email=USER["email"])
        self.controller.reset_model.find_active.return_value = {
            "id": 3,
            "user_id": USER["id"],
            "code_hash": generate_password_hash("123456"),
            "attempts": 0,
        }

        res = self.client.post("/api/verify-reset-code", json={"code": "123456"})

        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["redirect"], "/reset-password")
        self.controller.reset_model.mark_used.assert_called_once_with(3)
        with self.client.session_transaction() as sess:
            self.assertEqual(sess["password_reset_user_id"], USER["id"])
            self.assertGreater(sess["password_reset_expires"], time.time())

    def test_wrong_code_counts_an_attempt(self):
        self._set_session(reset_email=USER["email"])
        self.controller.reset_model.find_active.return_value = {
            "id": 3,
            "user_id": USER["id"],
            "code_hash": generate_password_hash("123456"),
            "attempts": 1,
        }

        res = self.client.post("/api/verify-reset-code", json={"code": "654321"})

        self.assertEqual(res.status_code, 400)
        self.controller.reset_model.increment_attempts.assert_called_once_with(3)
        self.controller.reset_model.mark_used.assert_not_called()
        self.assertIn("3 attempt(s) left", res.get_json()["errors"]["code"])

    def test_locked_code_rejects_further_guesses(self):
        self._set_session(reset_email=USER["email"])
        self.controller.reset_model.find_active.return_value = {
            "id": 3,
            "user_id": USER["id"],
            "code_hash": generate_password_hash("123456"),
            "attempts": config.RESET_CODE_MAX_ATTEMPTS,
        }

        res = self.client.post("/api/verify-reset-code", json={"code": "123456"})

        self.assertEqual(res.status_code, 400)
        self.controller.reset_model.mark_used.assert_not_called()

    def test_missing_or_expired_code_is_rejected(self):
        self._set_session(reset_email=USER["email"])
        self.controller.reset_model.find_active.return_value = None

        res = self.client.post("/api/verify-reset-code", json={"code": "123456"})

        self.assertEqual(res.status_code, 400)
        self.assertIn("Invalid or expired", res.get_json()["errors"]["code"])

    def test_verify_code_requires_six_digits(self):
        self._set_session(reset_email=USER["email"])

        res = self.client.post("/api/verify-reset-code", json={"code": "12ab"})

        self.assertEqual(res.status_code, 400)
        self.controller.reset_model.find_active.assert_not_called()

    def test_verify_code_requires_email_in_session(self):
        res = self.client.post("/api/verify-reset-code", json={"code": "123456"})

        self.assertEqual(res.status_code, 400)

    # Reset password

    def test_reset_password_updates_user_and_clears_session(self):
        self._grant_reset()

        res = self.client.post(
            "/api/reset-password",
            json={"password": STRONG_PASSWORD, "confirmPassword": STRONG_PASSWORD},
        )

        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["redirect"], "/login")
        self.controller.user_model.update_password.assert_called_once_with(
            USER["id"], STRONG_PASSWORD
        )
        self.controller.reset_model.delete_for_user.assert_called_once_with(USER["id"])
        with self.client.session_transaction() as sess:
            self.assertNotIn("password_reset_user_id", sess)
            self.assertNotIn("password_reset_expires", sess)
            self.assertNotIn("reset_email", sess)

    def test_reset_password_requires_verified_code(self):
        res = self.client.post(
            "/api/reset-password",
            json={"password": STRONG_PASSWORD, "confirmPassword": STRONG_PASSWORD},
        )

        self.assertEqual(res.status_code, 403)
        self.controller.user_model.update_password.assert_not_called()

    def test_reset_password_rejects_expired_grant(self):
        self._set_session(
            password_reset_user_id=USER["id"],
            password_reset_expires=time.time() - 1,
        )

        res = self.client.post(
            "/api/reset-password",
            json={"password": STRONG_PASSWORD, "confirmPassword": STRONG_PASSWORD},
        )

        self.assertEqual(res.status_code, 403)

    def test_reset_password_rejects_weak_password(self):
        self._grant_reset()

        res = self.client.post(
            "/api/reset-password",
            json={"password": "weakpass", "confirmPassword": "weakpass"},
        )

        self.assertEqual(res.status_code, 400)
        self.assertIn("password", res.get_json()["errors"])
        self.controller.user_model.update_password.assert_not_called()

    def test_reset_password_rejects_mismatch(self):
        self._grant_reset()

        res = self.client.post(
            "/api/reset-password",
            json={"password": STRONG_PASSWORD, "confirmPassword": "Other1!x"},
        )

        self.assertEqual(res.status_code, 400)
        self.assertIn("confirmPassword", res.get_json()["errors"])
        self.controller.user_model.update_password.assert_not_called()

    # Pages

    def test_forgot_page_is_connected(self):
        res = self.client.get("/forgot-password")
        html = res.get_data(as_text=True)

        self.assertEqual(res.status_code, 200)
        self.assertNotIn("Demo only", html)
        self.assertIn("password-reset.js", html)

    def test_reset_code_page_requires_email_in_session(self):
        res = self.client.get("/reset-code")
        self.assertEqual(res.status_code, 302)
        self.assertTrue(res.headers["Location"].endswith("/forgot-password"))

        self._set_session(reset_email=USER["email"])
        res = self.client.get("/reset-code")
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("Demo only", res.get_data(as_text=True))

    def test_reset_password_page_requires_verified_code(self):
        res = self.client.get("/reset-password")
        self.assertEqual(res.status_code, 302)
        self.assertTrue(res.headers["Location"].endswith("/forgot-password"))

        self._grant_reset()
        res = self.client.get("/reset-password")
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("Demo only", res.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
