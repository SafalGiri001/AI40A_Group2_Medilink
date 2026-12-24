import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from app.extensions import csrf
from app.models.hospital_model import HospitalModel
from app.routes.hospital_routes import HospitalRoutes


ROOT = Path(__file__).resolve().parents[1]


def _stub_pages(app):
    auth = Blueprint("auth", __name__)
    auth.add_url_rule("/login", "login", lambda: "login")
    auth.add_url_rule("/signup", "signup", lambda: "signup")
    auth.add_url_rule("/logout", "logout", lambda: "logout")
    app.register_blueprint(auth)

    pages = Blueprint("pages", __name__)
    for rule, endpoint in (
        ("/", "home"),
        ("/about", "about"),
        ("/contact", "contact"),
        ("/privacy-policy", "privacy"),
        ("/terms-of-use", "terms"),
        ("/first-aid", "first_aid"),
    ):
        pages.add_url_rule(rule, endpoint, lambda endpoint=endpoint: endpoint)
    app.register_blueprint(pages)

    map_bp = Blueprint("map", __name__)
    map_bp.add_url_rule("/map", "facility_map", lambda: "map")
    map_bp.add_url_rule("/hospitalsearch", "hospital_search", lambda: "search")
    app.register_blueprint(map_bp)

    emergency_bp = Blueprint("emergency", __name__)
    for rule, endpoint in (
        ("/emergencyfinder", "emergency_finder"),
        ("/emergency-support", "emergency_support"),
        ("/emergency-contact", "emergency_contact"),
        ("/emergency-qr", "emergency_qr"),
    ):
        emergency_bp.add_url_rule(rule, endpoint, lambda: endpoint)
    app.register_blueprint(emergency_bp)

    for name, rule, endpoint in (
        ("calendar", "/calendar", "index"),
        ("dashboard", "/dashboard", "dashboard"),
        ("doctors", "/doctors", "search"),
        ("health_history", "/health-history", "index"),
        ("medicine_reminder", "/medicine-reminder", "index"),
        ("prescriptions", "/prescription-checker", "checker"),
        ("prescription_records", "/prescriptions", "dashboard"),
        ("profile", "/profile", "profile"),
        ("vault", "/vault", "vault"),
        ("feedback", "/feedback", "index"),
    ):
        bp = Blueprint(name, __name__)
        bp.add_url_rule(rule, endpoint, lambda: name)
        app.register_blueprint(bp)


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

    @patch("app.controllers.hospital_controller.HospitalModel.get_reviews", return_value=[])
    @patch("app.controllers.hospital_controller.HospitalModel.get_by_id")
    def test_hospital_profile_uses_the_canonical_url(self, get_by_id, get_reviews):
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
        get_reviews.assert_called_once_with(4, None)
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
        self.assertNotIn("None", html)

    @patch("app.controllers.hospital_controller.HospitalModel.get_trauma_by_id")
    def test_unknown_trauma_profile_returns_404(self, get_trauma_by_id):
        get_trauma_by_id.return_value = None

        response = self.client.get("/hospitalprofile/trauma/9999")

        self.assertEqual(response.status_code, 404)


class HospitalModelTests(unittest.TestCase):
    def test_get_trauma_by_id_only_queries_trauma_centers(self):
        calls = []

        class FakeDatabase:
            def fetch_one(self, query, params=None):
                calls.append((query, params))
                return {
                    "id": 53,
                    "name": "Bir Hospital",
                    "facility_type": "hospital",
                    "address": "Mahaboudha, Kathmandu",
                    "city": "Kathmandu",
                    "phone": "+977-01-5321119",
                    "specialty": "Tertiary hospital",
                    "trauma_level": "Level 1",
                    "trauma_capability": "general_emergency_trauma",
                    "hours_badge": "Open 24 hours",
                    "emergency_available": 1,
                    "emergency_24_7": 1,
                    "verification_status": "verified",
                    "source_url": None,
                    "last_verified": None,
                }

            def close(self):
                pass

        with patch(
            "app.models.hospital_model.Database", return_value=FakeDatabase()
        ):
            hospital = HospitalModel.get_trauma_by_id(53)

        query, params = calls[0]
        self.assertIn("FROM trauma_centers", query)
        self.assertNotIn("hospital_services", query)
        self.assertEqual(params, (53,))
        self.assertTrue(hospital["is_trauma"])
        self.assertIn("24/7 Emergency Care", hospital["services"])
        self.assertEqual(hospital["departments"], [])
        self.assertEqual(hospital["facilities"], [])

    def test_hospital_fetch_decodes_json_columns(self):
        class FakeDatabase:
            def fetch_one(self, query, params=None):
                return {
                    "id": 4,
                    "name": "Test Hospital",
                    "facility_type": "hospital",
                    "address": "Kathmandu",
                    "city": "Kathmandu",
                    "latitude": 27.7,
                    "longitude": 85.3,
                    "overview": "Overview",
                    "phone": "123",
                    "emergency_phone": None,
                    "hours_badge": "Open 24 hours",
                    "opd_hours": "",
                    "er_hours": "",
                    "photo": None,
                    "specialty": "General care",
                    "tags": "Emergency",
                    "services_json": '["Emergency"]',
                    "departments_json": "[]",
                    "facilities_json": '[{"name": "Pharmacy", "desc": "Meds"}]',
                }

            def close(self):
                pass

        with patch(
            "app.models.hospital_model.Database", return_value=FakeDatabase()
        ):
            hospital = HospitalModel.get_by_id(4)

        self.assertEqual(hospital["services"], ["Emergency"])
        self.assertEqual(hospital["departments"], [])
        self.assertEqual(hospital["facilities"][0]["name"], "Pharmacy")
        self.assertNotIn("services_json", hospital)


class HospitalProfileAssetTests(unittest.TestCase):
    def test_hospital_profile_styles_are_scoped_and_responsive(self):
        styles = (
            ROOT / "app" / "static" / "css" / "hp_style.css"
        ).read_text(encoding="utf-8")

        for marker in (
            ".hospital-profile-page",
            ".hospital-cover-photo",
            "object-fit: cover",
            ".profile-grid",
            ".dept-table",
            ".facility-grid",
            ".emergency-card",
            "@media (max-width: 1000px)",
            "@media (max-width: 720px)",
            "prefers-reduced-motion: reduce",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, styles)

        self.assertNotIn(".sidebar", styles)
        self.assertNotRegex(styles, r"(?m)^body\s*\{")

    def test_hospital_profile_navigation_uses_the_interactive_map(self):
        template = (
            ROOT / "app" / "templates" / "hospitalprofile.html"
        ).read_text(encoding="utf-8")
        script = (
            ROOT / "app" / "static" / "js" / "map.js"
        ).read_text(encoding="utf-8")

        self.assertIn("url_for('map.facility_map'", template)
        self.assertNotIn("google.com/maps", template)
        for marker in (
            'parseCoordinate(params.get("lat"))',
            'parseCoordinate(params.get("lng"))',
            "findRequestedFacility(",
            "focusFacility(target.id)",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, script)


if __name__ == "__main__":
    unittest.main()
