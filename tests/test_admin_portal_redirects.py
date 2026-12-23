import unittest

from flask import Flask

from app.routes.portal_guard import (
    ADMIN_PORTAL_PATHS,
    register_admin_portal_guard,
)


def _create_guard_app():
    app = Flask("medilink-portal-guard-tests")
    app.secret_key = "test-secret"

    app.add_url_rule("/", "home", lambda: "home")
    app.add_url_rule("/about", "about", lambda: "about")
    app.add_url_rule("/dashboard", "dashboard.dashboard", lambda: "dashboard")
    app.add_url_rule(
        "/vault/shared/<token>", "shared_vault", lambda token: "shared"
    )

    for index, (prefix, _) in enumerate(ADMIN_PORTAL_PATHS):
        app.add_url_rule(prefix, f"patient_{index}", lambda: "patient")
        app.add_url_rule(
            prefix + "/<path:rest>",
            f"patient_{index}_sub",
            lambda rest: "patient",
        )

    register_admin_portal_guard(app)
    return app


class AdminPortalGuardTests(unittest.TestCase):
    def setUp(self):
        self.app = _create_guard_app()
        self.client = self.app.test_client()

    def _login_as(self, role):
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["role"] = role
            session["user_name"] = "Test User"

    def test_admin_is_redirected_to_matching_admin_dashboard_tab(self):
        self._login_as("admin")
        for path, tab in ADMIN_PORTAL_PATHS:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(
                    response.headers["Location"].endswith(
                        f"/dashboard?tab={tab}"
                    )
                )

    def test_admin_is_redirected_from_nested_patient_routes(self):
        self._login_as("admin")
        cases = (
            ("/doctors/42", "healthcare"),
            ("/prescriptions/7/edit", "users"),
            ("/vault/records/12", "users"),
            ("/emergency-qr/rotate", "emergency"),
        )
        for path, tab in cases:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(
                    response.headers["Location"].endswith(
                        f"/dashboard?tab={tab}"
                    )
                )

    def test_regular_user_keeps_patient_portal_access(self):
        self._login_as("user")
        for path, _ in ADMIN_PORTAL_PATHS:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)

    def test_admin_dashboard_and_public_pages_are_not_redirected(self):
        self._login_as("admin")
        for path in ("/dashboard", "/", "/about", "/vault/shared/secret"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main()
