import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from app.extensions import csrf, limiter
from app.models.health_history_model import HealthHistoryModel
from app.routes.health_history_routes import HealthHistoryRoutes


ROOT = Path(__file__).resolve().parents[1]


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)

    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)

    return bp


def create_health_history_app():
    app = Flask(
        "medilink-health-history-tests",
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
                ("/contact", "contact", "contact"),
                ("/privacy-policy", "privacy", "privacy"),
                ("/terms-of-use", "terms", "terms"),
                ("/first-aid", "first_aid", "first_aid"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "auth",
            [
                ("/login", "login", "login"),
                ("/signup", "signup", "signup"),
                ("/logout", "logout", "logout"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint("doctors", [("/doctors", "search", "doctors")])
    )
    app.register_blueprint(
        _stub_blueprint("calendar", [("/calendar", "index", "calendar")])
    )
    app.register_blueprint(
        _stub_blueprint(
            "map",
            [
                ("/map", "facility_map", "map"),
                ("/hospitalsearch", "hospital_search", "hospitalsearch"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint("profile", [("/profile", "profile", "profile")])
    )
    app.register_blueprint(
        _stub_blueprint("feedback", [("/feedback", "index", "feedback")])
    )
    app.register_blueprint(
        _stub_blueprint(
            "emergency",
            [
                ("/emergency-contact", "emergency_contact", "emergency-contact"),
                ("/emergency-support", "emergency_support", "emergency-support"),
                ("/emergencyfinder", "emergency_finder", "emergency-finder"),
                ("/emergency-qr", "emergency_qr", "emergency-qr"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "hospital",
            [
                ("/hospitalprofile", "profile", "hospitalprofile"),
                (
                    "/hospitalprofile/<int:hospital_id>",
                    "profile_by_id",
                    "hospitalprofile",
                ),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint("dashboard", [("/dashboard", "dashboard", "dashboard")])
    )
    app.register_blueprint(
        _stub_blueprint(
            "prescription_records",
            [("/prescriptions", "dashboard", "prescriptions")],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "prescriptions",
            [("/prescription-checker", "checker", "prescription-checker")],
        )
    )
    app.register_blueprint(_stub_blueprint("vault", [("/vault", "vault", "vault")]))
    app.register_blueprint(
        _stub_blueprint(
            "medicine_reminder",
            [("/medicine-reminder", "index", "medicine-reminder")],
        )
    )

    health_history_routes = HealthHistoryRoutes()
    health_history_routes.register()
    app.register_blueprint(health_history_routes.bp)

    return app, health_history_routes.controller


class SampleDatabase:
    def __init__(self):
        self.calls = []

    def fetch_all(self, query, params=None):
        self.calls.append((query, params))
        return []

    def close(self):
        pass


class HealthHistoryTests(unittest.TestCase):
    def setUp(self):
        self.app, self.controller = create_health_history_app()
        self.client = self.app.test_client()

    def login_as(self, user_id=1):
        with self.client.session_transaction() as session:
            session["user_id"] = user_id

    def sample_records(self):
        return [
            {
                "id": 2,
                "record_type": "report",
                "title": "Chest X-ray",
                "description": "Clear lungs.",
                "provider": "MediLink Diagnostics",
                "record_date": date(2025, 4, 8),
            },
            {
                "id": 1,
                "record_type": "diagnosis",
                "title": "Allergic rhinitis",
                "description": "Mild symptoms.",
                "provider": "Dr. Anil Karki",
                "record_date": date(2024, 3, 12),
            },
        ]

    def test_page_requires_login(self):
        response = self.client.get("/health-history")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_page_displays_records_chronologically(self):
        self.login_as()
        self.controller.health_history_model.for_user = (
            lambda *args, **kwargs: self.sample_records()
        )

        response = self.client.get("/health-history")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("Chest X-ray", html)
        self.assertIn("Allergic rhinitis", html)
        self.assertIn("2025-04-08", html)
        self.assertIn("Mild symptoms.", html)
        self.assertLess(
            html.index("Chest X-ray"), html.index("Allergic rhinitis")
        )

    def test_filters_are_passed_with_current_user_id(self):
        self.login_as(user_id=7)
        calls = []

        def fake_for_user(user_id, query="", record_type=""):
            calls.append((user_id, query, record_type))
            return []

        self.controller.health_history_model.for_user = fake_for_user

        response = self.client.get(
            "/health-history?q=allergy&type=diagnosis"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(calls, [(7, "allergy", "diagnosis")])
        self.assertIn(
            "No health history records match your search.",
            response.get_data(as_text=True),
        )

    def test_invalid_type_is_ignored_and_query_is_truncated(self):
        self.login_as(user_id=3)
        calls = []

        def fake_for_user(user_id, query="", record_type=""):
            calls.append((user_id, query, record_type))
            return []

        self.controller.health_history_model.for_user = fake_for_user

        self.client.get("/health-history?type=bogus&q=" + "a" * 150)

        self.assertEqual(calls, [(3, "a" * 100, "")])

    def test_record_content_is_html_escaped(self):
        self.login_as()
        self.controller.health_history_model.for_user = lambda *a, **k: [
            {
                "id": 1,
                "record_type": "report",
                "title": "<script>alert(1)</script>",
                "description": "Safe text",
                "provider": "Clinic",
                "record_date": date(2025, 1, 1),
            }
        ]

        response = self.client.get("/health-history")
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;", html)


class HealthHistoryModelTests(unittest.TestCase):
    def setUp(self):
        self.db = SampleDatabase()

    @patch("app.models.health_history_model.Database")
    def test_for_user_always_scopes_query_to_user(self, database_class):
        database_class.return_value = self.db
        model = HealthHistoryModel()

        model.for_user(42, query="heart", record_type="report")

        query, params = self.db.calls[0]
        self.assertIn("WHERE user_id = %s", query)
        self.assertIn("ORDER BY record_date DESC", query)
        self.assertEqual(params[0], 42)
        self.assertEqual(params[1], "report")
        self.assertEqual(params[2:], ("%heart%", "%heart%", "%heart%"))

    @patch("app.models.health_history_model.Database")
    def test_for_user_ignores_unknown_record_type(self, database_class):
        database_class.return_value = self.db
        model = HealthHistoryModel()

        model.for_user(42, record_type="bogus")

        query, params = self.db.calls[0]
        self.assertNotIn("record_type = %s", query)
        self.assertEqual(params, (42,))


if __name__ == "__main__":
    unittest.main()