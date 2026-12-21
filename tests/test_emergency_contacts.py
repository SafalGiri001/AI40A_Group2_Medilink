import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from app.extensions import csrf, limiter
from app.routes.emergency_routes import EmergencyRoutes


ROOT = Path(__file__).resolve().parents[1]


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)

    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)

    return bp


def create_emergency_test_app():
    app = Flask(
        "medilink-emergency-tests",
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
        _stub_blueprint("dashboard", [("/dashboard", "dashboard", "dashboard")])
    )
    app.register_blueprint(
        _stub_blueprint("doctors", [("/doctors", "search", "doctors")])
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
        _stub_blueprint(
            "prescriptions",
            [("/prescription-checker", "checker", "prescription-checker")],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "prescription_records",
            [("/prescriptions", "dashboard", "prescriptions")],
        )
    )
    app.register_blueprint(
        _stub_blueprint("vault", [("/vault", "vault", "vault")])
    )
    app.register_blueprint(
        _stub_blueprint(
            "health_history",
            [("/health-history", "index", "health-history")],
        )
    )
    app.register_blueprint(
        _stub_blueprint("calendar", [("/calendar", "index", "calendar")])
    )
    app.register_blueprint(
        _stub_blueprint("feedback", [("/feedback", "index", "feedback")])
    )

    emergency_routes = EmergencyRoutes()
    emergency_routes.register()
    app.register_blueprint(emergency_routes.bp)

    return app


class EmergencyContactsApiTests(unittest.TestCase):
    def setUp(self):
        self.app = create_emergency_test_app()
        self.client = self.app.test_client()

    @patch("app.controllers.emergency_controller.FacilityModel")
    @patch("app.controllers.emergency_controller.EmergencyContactModel")
    def test_api_contacts_appends_trauma_center_group(
        self, contact_model_class, facility_model_class
    ):
        contact_model_class.grouped.return_value = [
            {
                "category": "Ambulance Services",
                "items": [
                    {
                        "title": "National Ambulance Service",
                        "desc": "24/7 emergency medical transport",
                        "phone": "102",
                    }
                ],
            }
        ]
        facility_model_class.return_value.find_all_facilities.return_value = [
            {
                "type": "hospital",
                "name": "City General Hospital",
                "phone": "+977-01-555-0100",
            },
            {
                "type": "trauma",
                "name": "Bir Hospital",
                "phone": "+977-01-5321119",
                "city": "Kathmandu",
                "address": "Tundikhel, Kathmandu",
                "specialty": "24/7 emergency services & specialist care",
                "traumaLevel": "General Emergency Trauma",
                "hours": "Open 24 hours",
                "emergency247": True,
                "lat": 27.7043,
                "lng": 85.3144,
            },
            {
                "type": "trauma",
                "name": "Alka Hospital",
                "phone": "+977-01-5970795",
                "city": "Lalitpur",
                "address": "Jawalakhel, Lalitpur",
                "specialty": "",
                "traumaLevel": "Specialized Trauma Services",
                "hours": "Open 24 hours",
                "emergency247": True,
                "lat": 27.6746,
                "lng": 85.3151,
            },
            {
                "type": "pharmacy",
                "name": "Everest Pharmacy",
                "phone": "+977-01-4111000",
            },
        ]

        response = self.client.get("/api/emergency-contacts")

        self.assertEqual(response.status_code, 200)
        groups = response.get_json()
        self.assertEqual([group["kind"] for group in groups], ["hotline", "trauma"])
        self.assertEqual(groups[0]["category"], "Ambulance Services")

        trauma_group = groups[1]
        self.assertEqual(
            trauma_group["category"], "Trauma Centers & Emergency Hospitals"
        )
        self.assertEqual(
            [item["title"] for item in trauma_group["items"]],
            ["Bir Hospital", "Alka Hospital"],
        )
        bir, alka = trauma_group["items"]
        self.assertEqual(alka["city"], "Lalitpur")
        self.assertEqual(alka["desc"], "Specialized Trauma Services")
        self.assertEqual(bir["desc"], "24/7 emergency services & specialist care")
        self.assertEqual(bir["level"], "General Emergency Trauma")
        self.assertEqual(bir["phone"], "+977-01-5321119")
        self.assertEqual(bir["address"], "Tundikhel, Kathmandu")
        self.assertTrue(bir["emergency247"])
        self.assertEqual(bir["lat"], 27.7043)
        self.assertEqual(bir["lng"], 85.3144)

    @patch("app.controllers.emergency_controller.FacilityModel")
    @patch("app.controllers.emergency_controller.EmergencyContactModel")
    def test_api_contacts_omits_trauma_group_when_no_trauma_centers(
        self, contact_model_class, facility_model_class
    ):
        contact_model_class.grouped.return_value = []
        facility_model_class.return_value.find_all_facilities.return_value = [
            {"type": "hospital", "name": "City General Hospital"}
        ]

        response = self.client.get("/api/emergency-contacts")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), [])


class EmergencyPagesMarkupTests(unittest.TestCase):
    def setUp(self):
        self.app = create_emergency_test_app()
        self.client = self.app.test_client()
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

    def assert_shared_emergency_ui(self, html):
        self.assertIn("css/emergency-contact.css", html)
        self.assertIn("js/emergency-contact.js", html)
        self.assertIn('id="searchInput"', html)
        self.assertIn('id="clearSearchBtn"', html)
        self.assertIn('id="resetFiltersBtn"', html)
        self.assertIn('id="emergencyMeta"', html)
        self.assertIn('id="sectionsContainer"', html)
        self.assertIn('data-map-base="/map"', html)
        self.assertIn('class="card ec-toolbar"', html)

    def test_emergency_contact_page_uses_shared_ui_and_hero_actions(self):
        response = self.client.get("/emergency-contact")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assert_shared_emergency_ui(html)
        self.assertIn("Emergency Finder", html)
        self.assertIn("Emergency QR Card", html)
        self.assertIn('class="page-header emergency-hero"', html)

    def test_emergency_support_page_uses_shared_ui(self):
        response = self.client.get("/emergency-support")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assert_shared_emergency_ui(html)
        self.assertIn("Emergency QR Card", html)
        self.assertIn("Need help?", html)

    def test_emergency_script_handles_trauma_centers_and_filters(self):
        script = (
            ROOT / "app" / "static" / "js" / "emergency-contact.js"
        ).read_text(encoding="utf-8")

        self.assertIn("/api/emergency-contacts", script)
        self.assertIn('group.kind === "trauma"', script)
        self.assertIn("data-trauma-city", script)
        self.assertIn("Directions", script)
        self.assertIn("selectedTraumaCity", script)


if __name__ == "__main__":
    unittest.main()
