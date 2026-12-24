import logging
from logging.handlers import RotatingFileHandler
import os
import unittest
from datetime import timedelta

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

    def test_secure_cookie_flag_honours_the_environment_value(self):
        import subprocess
        import sys

        env = os.environ.copy()
        env["SESSION_COOKIE_SECURE"] = "1"
        enabled = subprocess.check_output(
            [
                sys.executable,
                "-c",
                "import config; print(config.SESSION_COOKIE_SECURE)",
            ],
            cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            env=env,
            text=True,
        ).strip()
        self.assertEqual(enabled, "True")

        env["SESSION_COOKIE_SECURE"] = "0"
        disabled = subprocess.check_output(
            [
                sys.executable,
                "-c",
                "import config; print(config.SESSION_COOKIE_SECURE)",
            ],
            cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            env=env,
            text=True,
        ).strip()
        self.assertEqual(disabled, "False")

    def test_session_timeout_and_auth_expiry_settings_have_safe_defaults(self):
        self.assertGreaterEqual(config.SESSION_TIMEOUT_MINUTES, 1)
        self.assertGreaterEqual(config.PASSWORD_RESET_EXPIRY_MINUTES, 1)
        self.assertGreaterEqual(config.MFA_CODE_EXPIRY_MINUTES, 1)
        self.assertGreaterEqual(config.MFA_MAX_ATTEMPTS, 1)

    def test_emergency_qr_audit_logger_writes_to_configured_file(self):
        app = create_app()
        logger = logging.getLogger("medilink.emergency_qr")

        self.assertEqual(app.config["LOG_FILE"], config.LOG_FILE)
        self.assertEqual(app.config["LOG_LEVEL"], config.LOG_LEVEL)
        self.assertEqual(logger.getEffectiveLevel(), getattr(logging, config.LOG_LEVEL))
        self.assertTrue(
            any(
                isinstance(handler, RotatingFileHandler)
                and os.path.abspath(handler.baseFilename)
                == os.path.abspath(config.LOG_FILE)
                for handler in logger.handlers
            )
        )

    def test_auth_security_logger_writes_to_the_same_configured_file(self):
        app = create_app()
        logger = logging.getLogger("medilink.auth")

        self.assertEqual(logger.getEffectiveLevel(), getattr(logging, config.LOG_LEVEL))
        self.assertTrue(
            any(
                isinstance(handler, RotatingFileHandler)
                and os.path.abspath(handler.baseFilename)
                == os.path.abspath(config.LOG_FILE)
                for handler in logger.handlers
            )
        )

    def test_missing_schema_errors_render_setup_required_page(self):
        app = create_app()

        @app.route("/__setup-error/<error_type>/<int:code>")
        def setup_error(error_type, code):
            error_class = (
                ProgrammingError
                if error_type == "programming"
                else OperationalError
            )
            raise error_class(code, "schema mismatch")

        client = app.test_client()
        for error_type in ("programming", "operational"):
            for code in (1054, 1146):
                with self.subTest(error_type=error_type, code=code):
                    response = client.get(
                        f"/__setup-error/{error_type}/{code}"
                    )
                    self.assertEqual(response.status_code, 503)
                    self.assertIn(
                        "Database setup required", response.get_data(as_text=True)
                    )


if __name__ == "__main__":
    unittest.main()
