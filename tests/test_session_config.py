import unittest
from datetime import timedelta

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


if __name__ == "__main__":
    unittest.main()
