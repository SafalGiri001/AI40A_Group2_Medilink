import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import unittest
from datetime import timedelta
from unittest.mock import patch

from pymysql.err import OperationalError, ProgrammingError

import config
from app import create_app, too_many_requests
from tests.auth_helpers import create_auth_test_app


ROOT = Path(__file__).resolve().parents[1]


class SessionConfigTests(unittest.TestCase):
    def test_remember_session_lifetime_is_long_and_refreshed(self):
        app = create_app()

        self.assertEqual(
            app.config["PERMANENT_SESSION_LIFETIME"],
            timedelta(days=config.REMEMBER_SESSION_DAYS),
        )
        self.assertGreaterEqual(
            app.config["PERMANENT_SESSION_LIFETIME"], timedelta(days=1)
        )
        self.assertTrue(app.config["SESSION_REFRESH_EACH_REQUEST"])

    def test_session_cookie_flags_are_hardened(self):
        app = create_app()

        self.assertTrue(app.config["SESSION_COOKIE_HTTPONLY"])
        self.assertEqual(app.config["SESSION_COOKIE_SAMESITE"], "Lax")
        self.assertEqual(
            app.config["SESSION_COOKIE_SECURE"], config.SESSION_COOKIE_SECURE
        )

    def test_emergency_qr_audit_logger_writes_to_configured_file(self):
        app = create_app()
        logger = logging.getLogger("medilink")
        audit_logger = logging.getLogger("medilink.emergency_qr")

        self.assertEqual(app.config["LOG_FILE"], config.LOG_FILE)
        self.assertEqual(app.config["LOG_LEVEL"], config.LOG_LEVEL)
        self.assertEqual(
            audit_logger.getEffectiveLevel(), getattr(logging, config.LOG_LEVEL)
        )
        self.assertTrue(audit_logger.propagate)
        self.assertTrue(
            any(
                isinstance(handler, RotatingFileHandler)
                and os.path.abspath(handler.baseFilename)
                == os.path.abspath(config.LOG_FILE)
                for handler in logger.handlers
            )
        )

    def test_app_errors_are_written_to_the_same_log_file(self):
        app = create_app()

        self.assertTrue(
            any(
                isinstance(handler, RotatingFileHandler)
                and os.path.abspath(handler.baseFilename)
                == os.path.abspath(config.LOG_FILE)
                for handler in app.logger.handlers
            )
        )

    def test_upload_limit_is_configured(self):
        app = create_app()

        self.assertEqual(
            app.config["MAX_CONTENT_LENGTH"],
            config.MAX_CONTENT_LENGTH_MB * 1024 * 1024,
        )
        self.assertTrue(config.PASSWORD_RATE_LIMIT)

    def test_missing_secret_key_fails_fast(self):
        with patch.object(config, "SECRET_KEY", None):
            with self.assertRaises(RuntimeError):
                create_app()

    def test_missing_schema_errors_render_setup_required_page(self):
        app = create_app()

        @app.route("/__setup-error/<int:code>")
        def setup_error(code):
            raise ProgrammingError(code, "schema mismatch")

        @app.route("/__operational-setup-error/<int:code>")
        def operational_setup_error(code):
            raise OperationalError(code, "unknown column")

        client = app.test_client()
        for code in (1054, 1146):
            with self.subTest(code=code):
                response = client.get(f"/__setup-error/{code}")
                self.assertEqual(response.status_code, 503)
                self.assertIn(
                    "Database setup required", response.get_data(as_text=True)
                )

        response = client.get("/__operational-setup-error/1054")
        self.assertEqual(response.status_code, 503)
        self.assertIn("Database setup required", response.get_data(as_text=True))


class SecurityHeadersAndRateLimitTests(unittest.TestCase):
    def setUp(self):
        self.app, _ = create_auth_test_app()
        self.client = self.app.test_client()

    def test_security_headers_are_added_to_responses(self):
        response = self.client.get("/")

        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(
            response.headers["Referrer-Policy"], "strict-origin-when-cross-origin"
        )
        policy = response.headers["Content-Security-Policy"]
        self.assertIn("default-src 'self'", policy)
        self.assertIn("frame-ancestors 'none'", policy)
        self.assertIn("object-src 'none'", policy)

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


class LocalNetworkBindingTests(unittest.TestCase):
    def test_app_binds_to_configurable_lan_host_and_port(self):
        app_source = (ROOT / "app.py").read_text(encoding="utf-8")
        config_source = (ROOT / "config.py").read_text(encoding="utf-8")
        env_example = (ROOT / ".env.example").read_text(encoding="utf-8")

        self.assertIn("host=config.FLASK_HOST", app_source)
        self.assertIn("port=config.FLASK_PORT", app_source)
        self.assertIn('FLASK_HOST = os.getenv("FLASK_HOST", "0.0.0.0")', config_source)
        self.assertIn('FLASK_PORT = int(os.getenv("FLASK_PORT", "5000"))', config_source)
        self.assertIn("FLASK_HOST=0.0.0.0", env_example)
        self.assertIn("FLASK_PORT=5000", env_example)


if __name__ == "__main__":
    unittest.main()
