import datetime
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from app.extensions import csrf, limiter
from app.models.facility_model import FacilityModel
from app.routes.dashboard_routes import DashboardRoutes
from app.routes.map_routes import MapRoutes

import seed


ROOT = Path(__file__).resolve().parents[1]

class HospitalDirectoryDatasetTests(unittest.TestCase):
    def test_verified_trauma_conflicts_use_reconciled_live_values(self):
        by_name = {item["name"]: item for item in seed.TRAUMA_HOSPITALS}

        self.assertEqual(by_name["Bir Hospital"]["phone"], "+977-01-5321119")
        self.assertEqual(by_name["Patan Hospital"]["phone"], "+977-01-5422278")
        self.assertEqual(
            by_name["Kathmandu Medical College Teaching Hospital"]["phone"],
            "+977-01-4576152",
        )
        self.assertEqual(by_name["Shree Birendra Hospital"]["phone"], "+977-01-5371940")
        self.assertEqual(by_name["Nepal Police Hospital"]["phone"], "+977-01-5971940")
        self.assertEqual(
            by_name["HAMS Hospital"]["address"],
            "Mandikhatar Road, Dhumbarahi, Kathmandu",
        )
        self.assertEqual(
            by_name["Grande International Hospital"]["address"],
            "Dhapasi, Kathmandu",
        )
        self.assertEqual(
            by_name["Bhaktapur Hospital"]["address"],
            "Dudhpati, Bhaktapur",
        )
        for name in (
            "Bir Hospital",
            "Patan Hospital",
            "Kathmandu Medical College Teaching Hospital",
            "Shree Birendra Hospital",
            "Nepal Police Hospital",
            "Grande International Hospital",
            "HAMS Hospital",
            "Bhaktapur Hospital",
        ):
            self.assertEqual(by_name[name]["hours_badge"], "Open 24 hours")
            datetime.date.fromisoformat(by_name[name]["last_verified"])


class _FakeFacilityDB:
    def __init__(self, hospitals=None, trauma=None):
        self.hospitals = hospitals or []
        self.trauma = trauma or []
        self.queries = []
        self.closed = False

    def fetch_all(self, query, params=None):
        self.queries.append((query, params))
        if "FROM hospitals" in query:
            return [dict(row) for row in self.hospitals]
        return [dict(row) for row in self.trauma]

    def close(self):
        self.closed = True


def _hospital_row(**overrides):
    row = {
        "id": 7,
        "name": "Om Hospital & Research Centre",
        "facility_type": "hospital",
        "address": "Chabahil, Kathmandu 44600",
        "city": "Kathmandu",
        "phone": "+977-01-4566178",
        "specialty": "Multi-specialty & cardiac care",
        "hours_badge": "Open 24 hours",
        "er_hours": "Open 24 hours",
        "services": json.dumps(["Cardiology", "Emergency"]),
        "latitude": 27.7175,
        "longitude": 85.3455,
    }
    row.update(overrides)
    return row


def _pharmacy_row(**overrides):
    row = {
        "id": 11,
        "name": "Seven To Seven Pharmacy",
        "facility_type": "pharmacy",
        "address": "Sinamangal, Kathmandu",
        "city": "Kathmandu",
        "phone": "+977-01-4112233",
        "specialty": "Pharmacy",
        "hours_badge": "Open 24 hours",
        "er_hours": "",
        "services": json.dumps([]),
        "latitude": 27.69,
        "longitude": 85.34,
    }
    row.update(overrides)
    return row


def _trauma_row(**overrides):
    row = {
        "id": 3,
        "name": "Bir Hospital",
        "facility_type": "hospital",
        "address": "Mahaboudha, Kathmandu",
        "city": "Kathmandu",
        "phone": "+977-01-5321119",
        "specialty": "General Emergency Trauma",
        "trauma_level": "General Emergency Trauma",
        "trauma_capability": "general_emergency_trauma",
        "hours_badge": "Open 24 hours",
        "emergency_available": 1,
        "emergency_24_7": 1,
        "verification_status": "verified",
        "source_url": "https://example.com/bir",
        "last_verified": "2026-12-16",
        "latitude": 27.7056125,
        "longitude": 85.3137698,
    }
    row.update(overrides)
    return row


class HospitalDirectorySearchTests(unittest.TestCase):
    def test_all_search_includes_hospitals_pharmacies_and_trauma(self):
        fake_db = _FakeFacilityDB(
            hospitals=[_hospital_row(), _pharmacy_row()], trauma=[_trauma_row()]
        )
        with patch("app.models.facility_model.Database", return_value=fake_db):
            results = FacilityModel().search_hospitals()

        names = [item["name"] for item in results]
        self.assertEqual(
            names,
            ["Bir Hospital", "Om Hospital & Research Centre", "Seven To Seven Pharmacy"],
        )
        self.assertEqual(len(fake_db.queries), 3)
        by_name = {item["name"]: item for item in results}
        self.assertEqual(by_name["Bir Hospital"]["category"], "trauma")
        self.assertIs(by_name["Bir Hospital"]["open_24_7"], True)
        self.assertEqual(by_name["Bir Hospital"]["services_summary"], "")
        self.assertEqual(by_name["Seven To Seven Pharmacy"]["category"], "pharmacy")
        self.assertEqual(by_name["Seven To Seven Pharmacy"]["categoryLabel"], "Pharmacy")
        self.assertIs(by_name["Seven To Seven Pharmacy"]["open_24_7"], True)
        self.assertEqual(by_name["Om Hospital & Research Centre"]["category"], "specialty")
        self.assertIs(by_name["Om Hospital & Research Centre"]["open_24_7"], True)

    def test_pharmacy_category_only_queries_pharmacies_and_supports_open24(self):
        fake_db = _FakeFacilityDB(hospitals=[_pharmacy_row()])
        with patch("app.models.facility_model.Database", return_value=fake_db):
            results = FacilityModel().search_hospitals(
                q="seven", category="pharmacy", city="Kathmandu", open24=True
            )

        self.assertEqual(len(results), 1)
        self.assertEqual(len(fake_db.queries), 1)
        query, params = fake_db.queries[0]
        self.assertIn("facility_type = 'pharmacy'", query)
        self.assertIn("hours_badge LIKE %s OR er_hours LIKE %s", query)
        self.assertEqual(params, ("%seven%",) * 4 + ("%Kathmandu%", "%24%", "%24%"))

    def test_duplicate_exact_names_prefer_the_verified_trauma_row(self):
        fake_db = _FakeFacilityDB(
            hospitals=[
                _hospital_row(
                    id=1,
                    name="Bir Hospital",
                    phone="+977-01-0000000",
                    specialty="",
                )
            ],
            trauma=[_trauma_row()],
        )
        with patch("app.models.facility_model.Database", return_value=fake_db):
            results = FacilityModel().search_hospitals()

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["category"], "trauma")
        self.assertEqual(results[0]["phone"], "+977-01-5321119")


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)
    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)
    return bp


def create_hospital_search_app(model):
    app = Flask(
        "medilink-hospital-directory-tests",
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
        _stub_blueprint("doctors", [("/doctors", "search", "doctors")])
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
        _stub_blueprint(
            "emergency",
            [
                ("/emergency-contact", "emergency_contact", "emergency-contact"),
                ("/emergency-support", "emergency_support", "emergency-support"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "hospital",
            [("/hospitalprofile", "profile", "hospitalprofile")],
        )
    )

    app.register_blueprint(
        _stub_blueprint("calendar", [("/calendar", "index", "calendar")])
    )
    app.register_blueprint(
        _stub_blueprint("feedback", [("/feedback", "index", "feedback")])
    )

    dashboard_routes = DashboardRoutes()
    dashboard_routes.register()
    app.register_blueprint(dashboard_routes.bp)

    with patch("app.controllers.map_controller.FacilityModel", return_value=model):
        map_routes = MapRoutes()
        map_routes.register()
        app.register_blueprint(map_routes.bp)

    return app


class HospitalDirectoryPageTests(unittest.TestCase):
    def setUp(self):
        self.model = unittest.mock.Mock()
        self.model.search_hospitals.return_value = [
            {
                "id": "hospital-7",
                "name": "Om Hospital & Research Centre",
                "category": "specialty",
                "categoryLabel": "Specialty Hospital",
                "specialty": "Multi-specialty & cardiac care",
                "services_summary": "Cardiology, Emergency",
                "city": "Kathmandu",
                "address": "Chabahil, Kathmandu 44600",
                "phone": "+977-01-4566178",
                "hours_text": "Open 24 hours",
                "open_24_7": True,
                "lat": 27.7175,
                "lng": 85.3455,
            }
        ]
        self.app = create_hospital_search_app(self.model)
        self.client = self.app.test_client()
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

    def test_page_uses_canonical_model_and_shared_portal_shell(self):
        response = self.client.get(
            "/hospitalsearch",
            query_string={
                "keyword": "om",
                "category": "pharmacy",
                "city": "Kathmandu",
                "open_24_7": "1",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.model.search_hospitals.assert_called_once_with()
        html = response.get_data(as_text=True)
        self.assertIn('class="portal-shell"', html)
        self.assertIn('id="portalMenu"', html)
        self.assertIn("js/portal-menu.js", html)
        self.assertIn("js/hospitalsearch.js", html)
        self.assertIn("css/portal.css", html)
        self.assertIn("css/hospitalsearch.css", html)
        self.assertIn('id="mlSearchForm"', html)
        self.assertIn('action="/hospitalsearch"', html)
        self.assertIn('value="om"', html)
        self.assertIn('value="pharmacy" selected', html)
        self.assertIn('value="Kathmandu" selected', html)
        self.assertIn('name="open_24_7" value="1" checked', html)
        self.assertIn('id="mlHospitals"', html)
        self.assertIn("Om Hospital", html)
        self.assertIn("Research Centre", html)
        self.assertIn('data-profile-base="/hospitalprofile/"', html)

    def test_standalone_route_is_part_of_map_blueprint(self):
        rules = {rule.rule: rule.endpoint for rule in self.app.url_map.iter_rules()}
        self.assertEqual(rules["/hospitalsearch"], "map.hospital_search")


class HospitalDirectoryAssetTests(unittest.TestCase):
    def setUp(self):
        self.template = (
            ROOT / "app" / "templates" / "hospitalsearch.html"
        ).read_text(encoding="utf-8")
        self.script = (
            ROOT / "app" / "static" / "js" / "hospitalsearch.js"
        ).read_text(encoding="utf-8")
        self.styles = (
            ROOT / "app" / "static" / "css" / "hospitalsearch.css"
        ).read_text(encoding="utf-8")

    def test_template_has_search_filters_detail_and_actions(self):
        for marker in (
            'id="mlSearchInput"',
            'id="mlCategorySelect"',
            'id="mlCitySelect"',
            'id="mlOpen24Checkbox"',
            'id="mlDirectoryList"',
            'id="mlDetailName"',
            'id="mlDetailPhone"',
            'id="mlDetailHours"',
            'id="mlCallBtn"',
            'id="mlDirectionsLink"',
            'id="mlProfileLink"',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.template)

    def test_script_keeps_pharmacies_and_trauma_centers(self):
        self.assertNotIn('category !== "pharmacy"', self.script)
        self.assertNotIn('category !== "trauma"', self.script)
        self.assertIn("row.open_24_7", self.script)
        self.assertIn("row.emergency_24_7", self.script)
        self.assertIn("h.tags.includes(selectedCategory)", self.script)

    def test_profile_link_handles_hospitals_and_trauma_centers_only(self):
        self.assertIn(r"^hospital-(\d+)$", self.script)
        self.assertIn(r"^trauma-(\d+)$", self.script)
        self.assertIn("trauma/${traumaMatch[1]}", self.script)
        self.assertIn('toLowerCase() === "pharmacy"', self.script)
        self.assertNotIn("/hospitalprofile/${encodeURIComponent(h.id)}", self.script)
        self.assertIn("profileLink.classList.add", self.script)

    def test_search_filters_use_shared_select_control(self):
        self.assertIn(
            'id="mlCategorySelect" name="category" class="field select-control"',
            self.template,
        )
        self.assertIn(
            'id="mlCitySelect" name="city" class="field select-control"',
            self.template,
        )

    def test_directions_link_sends_coordinates_and_facility_name(self):
        self.assertIn('params.set("lat"', self.script)
        self.assertIn('params.set("lng"', self.script)
        self.assertIn('params.set("q"', self.script)

    def test_directory_is_linked_from_shared_navigation_and_shortcuts(self):
        for relative in (
            "app/templates/partials/portal_menu.html",
            "app/templates/partials/site_header.html",
            "app/templates/homepage.html",
            "app/templates/dashboard.html",
        ):
            with self.subTest(template=relative):
                text = (ROOT / relative).read_text(encoding="utf-8")
                self.assertIn("map.hospital_search", text)

    def test_styles_include_directory_layout_and_responsive_rules(self):
        for marker in (
            ".search-bar",
            ".map-layout",
            ".facility-grid",
            ".facility-item",
            ".detail-card",
            ".badge-pharmacy",
            "@media (max-width: 960px)",
            "prefers-reduced-motion: reduce",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.styles)


if __name__ == "__main__":
    unittest.main()
