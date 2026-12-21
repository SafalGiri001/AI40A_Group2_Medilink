import logging
from logging.handlers import RotatingFileHandler
import os
import unittest
from datetime import timedelta
from unittest.mock import patch

from pymysql.err import OperationalError, ProgrammingError

import config
from app import create_app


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


if __name__ == "__main__":
    unittest.main()
