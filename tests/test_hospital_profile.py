import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from app.extensions import csrf
from app.routes import HospitalRoutes


ROOT = Path(__file__).resolve().parents[1]


def _stub_pages(app):
    auth = Blueprint("auth", __name__)

    @auth.get("/login")
    def login():
        return "login"

    @auth.get("/signup")
    def signup():
        return "signup"

    @auth.get("/logout")
    def logout():
        return "logout"

    app.register_blueprint(auth)

    pages = Blueprint("pages", __name__)

    @pages.get("/")
    def home():
        return "home"

    @pages.get("/about")
    def about():
        return "about"

    @pages.get("/contact")
    def contact():
        return "contact"

    @pages.get("/privacy-policy")
    def privacy():
        return "privacy"

    @pages.get("/terms-of-use")
    def terms():
        return "terms"

    @pages.get("/first-aid")
    def first_aid():
        return "first-aid"

    app.register_blueprint(pages)

    for name, rule, endpoint in (
        ("doctors", "/doctors", "search"),
        ("prescriptions", "/prescription-checker", "checker"),
        ("prescription_records", "/prescriptions", "dashboard"),
        ("dashboard", "/dashboard", "dashboard"),
        ("health_history", "/health-history", "index"),
        ("vault", "/vault", "vault"),
        ("profile", "/profile", "profile"),
    ):
        bp = Blueprint(name, __name__)
        bp.add_url_rule(rule, endpoint, lambda: name)
        app.register_blueprint(bp)

    map_bp = Blueprint("map", __name__)
    map_bp.add_url_rule("/map", "facility_map", lambda: "map")
    map_bp.add_url_rule("/hospitalsearch", "hospital_search", lambda: "hospitalsearch")
    app.register_blueprint(map_bp)

    emergency_bp = Blueprint("emergency", __name__)
    emergency_bp.add_url_rule("/emergency-support", "emergency_support", lambda: "support")
    emergency_bp.add_url_rule("/emergency-contact", "emergency_contact", lambda: "contact")
    emergency_bp.add_url_rule("/emergency-qr", "emergency_qr", lambda: "qr")
    app.register_blueprint(emergency_bp)


def create_hospital_profile_app():
    app = Flask(
        "medilink-hospital-profile-tests",
        template_folder=str(ROOT / "app" / "templates"),
        static_folder=str(ROOT / "app" / "static"),
    )
    app.secret_key = "test-secret"
    app.config["WTF_CSRF_ENABLED"] = False
    csrf.init_app(app)
    _stub_pages(app)

    hospital_routes = HospitalRoutes()
    hospital_routes.register()
    app.register_blueprint(hospital_routes.bp)

    return app


class HospitalProfileTests(unittest.TestCase):
    def setUp(self):
        self.app = create_hospital_profile_app()
        self.client = self.app.test_client()

    @patch("app.controllers.hospital_controller.HospitalModel.get_by_id")
    def test_hospital_profile_uses_the_canonical_url(self, get_by_id):
        get_by_id.return_value = {
            "id": 4,
            "name": "Test Hospital",
            "city": "Kathmandu",
            "overview": "Overview",
            "address": "Test address",
            "phone": "123",
            "opd_hours": "8-5",
            "er_hours": "24 hours",
            "emergency_phone": "911",
            "departments": [],
            "facilities": [],
        }

        response = self.client.get("/hospitalprofile/4")

        self.assertEqual(response.status_code, 200)
        get_by_id.assert_called_once_with(4)
        self.assertIn(b"Test Hospital", response.data)

    @patch("app.controllers.hospital_controller.HospitalModel.get_by_id")
    def test_hospital_profile_hides_empty_sections_and_links_to_directory(
        self, get_by_id
    ):
        get_by_id.return_value = {
            "id": 405,
            "name": "Kathmandu Model Hospital",
            "city": "Kathmandu",
            "overview": None,
            "specialty": "General & emergency care",
            "address": "Red Cross Marg, Kathmandu 44600",
            "phone": "+977-01-5340806",
            "opd_hours": "",
            "er_hours": "Open 24 hours",
            "emergency_phone": None,
            "tags": "Emergency · Surgery",
            "services": ["Emergency", "Surgery"],
            "departments": [],
            "facilities": [],
        }

        response = self.client.get("/hospitalprofile/405")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("General &amp; emergency care", html)
        self.assertIn(">Emergency</li>", html)
        self.assertIn(">Open 24 hours<", html)
        self.assertNotIn("None", html)
        self.assertNotIn("Departments &amp; specialties", html)
        self.assertNotIn("Hospital facilities", html)
        self.assertNotIn("Emergency contact", html)
        self.assertIn('href="/hospitalsearch"', html)

    @patch("app.controllers.hospital_controller.HospitalModel.get_trauma_by_id")
    def test_trauma_profile_renders_from_trauma_table(self, get_trauma_by_id):
        get_trauma_by_id.return_value = {
            "id": 53,
            "name": "Bir Hospital",
            "is_trauma": True,
            "address": "Mahaboudha, Kathmandu",
            "phone": "+977-01-5321119",
            "emergency_phone": "+977-01-5321119",
            "overview": "Tertiary public hospital with 24/7 emergency services",
            "specialty": "Tertiary public hospital with 24/7 emergency services",
            "tags": "Hospital · Trauma Center · Verified",
            "services": ["General Emergency Trauma", "24/7 Emergency Care"],
            "er_hours": "Open 24 hours",
            "opd_hours": "",
            "departments": [],
            "facilities": [],
        }

        response = self.client.get("/hospitalprofile/trauma/53")

        self.assertEqual(response.status_code, 200)
        get_trauma_by_id.assert_called_once_with(53)
        html = response.get_data(as_text=True)
        self.assertIn("Bir Hospital", html)
        self.assertIn("Trauma center profile", html)
        self.assertIn("General Emergency Trauma", html)

    @patch("app.controllers.hospital_controller.HospitalModel.get_trauma_by_id")
    def test_unknown_trauma_profile_returns_404(self, get_trauma_by_id):
        get_trauma_by_id.return_value = None

        response = self.client.get("/hospitalprofile/trauma/9999")

        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
