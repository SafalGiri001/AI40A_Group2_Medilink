import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from app.extensions import csrf, limiter
from app.routes.admin_routes import AdminRoutes


ROOT = Path(__file__).resolve().parents[1]
ADMIN_PAGES = ("/admin/users", "/admin/hospitals", "/admin/emergency")


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)

    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)

    return bp


def create_admin_test_app():
    app = Flask(
        "medilink-admin-page-tests",
        template_folder=str(ROOT / "app" / "templates"),
        static_folder=str(ROOT / "app" / "static"),
    )
    app.secret_key = "test-secret"
    app.config["WTF_CSRF_ENABLED"] = False
    app.config["RATELIMIT_ENABLED"] = False
    csrf.init_app(app)
    limiter.init_app(app)

    @app.context_processor
    def inject_current_year():
        return {"current_year": 2026}

    app.register_blueprint(
        _stub_blueprint(
            "pages",
            [
                ("/", "home", "home"),
                ("/about", "about", "about"),
                ("/privacy-policy", "privacy", "privacy"),
                ("/terms-of-use", "terms", "terms"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "auth",
            [
                ("/login", "login", "login"),
                ("/logout", "logout", "logout"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "dashboard",
            [("/dashboard", "dashboard", "dashboard")],
        )
    )

    admin_routes = AdminRoutes()
    admin_routes.register()
    app.register_blueprint(admin_routes.bp)

    return app


class AdminPortalPageTests(unittest.TestCase):
    def setUp(self):
        self.app = create_admin_test_app()
        self.client = self.app.test_client()

    def _login_as_admin(self, name="Safal Giri"):
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["role"] = "admin"
            session["user_name"] = name

    def test_admin_portal_pages_require_admin_role(self):
        for path in ADMIN_PAGES:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 302)
                self.assertIn("/login", response.headers["Location"])

                with self.client.session_transaction() as session:
                    session["user_id"] = 2
                    session["role"] = "user"

                response = self.client.get(path)
                self.assertEqual(response.status_code, 302)
                self.assertIn("/dashboard", response.headers["Location"])

                with self.client.session_transaction() as session:
                    session.clear()

    @patch("app.controllers.admin_controller.UserModel")
    def test_admin_users_page_renders_live_accounts(self, user_model_class):
        user_model_class.return_value.count_all.return_value = 3
        user_model_class.return_value.find_all.return_value = [
            {
                "name": "Asha Rai",
                "email": "asha@example.com",
                "role": "admin",
                "created_at": datetime(2026, 12, 16, 10, 0),
            },
            {
                "name": "Bikash Thapa",
                "email": "bikash@example.com",
                "role": "user",
                "created_at": None,
            },
            {
                "name": "Sita Gurung",
                "email": "sita@example.com",
                "role": "user",
                "created_at": None,
            },
        ]
        self._login_as_admin()

        response = self.client.get("/admin/users")

        self.assertEqual(response.status_code, 200)
        html = response.data.decode()
        self.assertRegex(html, r"Total Users</p>\s*<h2>3</h2>")
        self.assertRegex(html, r"Administrators</p>\s*<h2>1</h2>")
        self.assertRegex(html, r"Regular Users</p>\s*<h2>2</h2>")
        self.assertIn("Asha Rai", html)
        self.assertIn("asha@example.com", html)
        self.assertIn("Bikash Thapa", html)
        self.assertIn("Sita Gurung", html)
        self.assertIn("16 Dec 2026", html)
        for fake in ("12,480", "8,620", "42,150", "99.98%", "Aarav Sharma"):
            self.assertNotIn(fake, html)
        self.assertNotIn("Health Records System Health", html)


if __name__ == "__main__":
    unittest.main()
