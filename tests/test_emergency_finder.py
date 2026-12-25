import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from app.extensions import csrf
from app.models.facility_model import FacilityModel
from app.routes.emergency_routes import EmergencyRoutes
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

    for name, rule, endpoint in (
        ("calendar", "/calendar", "index"),
        ("dashboard", "/dashboard", "dashboard"),
        ("doctors", "/doctors", "search"),
        ("feedback", "/feedback", "index"),
        ("health_history", "/health-history", "index"),
        ("medicine_reminder", "/medicine-reminder", "index"),
        ("prescriptions", "/prescription-checker", "checker"),
        ("prescription_records", "/prescriptions", "dashboard"),
        ("profile", "/profile", "profile"),
        ("vault", "/vault", "vault"),
    ):
        bp = Blueprint(name, __name__)
        bp.add_url_rule(rule, endpoint, lambda name=name: name)
        app.register_blueprint(bp)


def create_emergency_finder_app():
    app = Flask(
        "medilink-emergency-finder-tests",
        template_folder=str(ROOT / "app" / "templates"),
        static_folder=str(ROOT / "app" / "static"),
    )
    app.secret_key = "test-secret"
    app.config["WTF_CSRF_ENABLED"] = False
    csrf.init_app(app)
    app.context_processor(lambda: {"current_year": 2026})
    _stub_pages(app)

    for routes_class in (EmergencyRoutes, HospitalRoutes):
        routes = routes_class()
        routes.register()
        app.register_blueprint(routes.bp)

    return app


def _emergency_row(
    record_id,
    name,
    *,
    category="specialty",
    emergency_available=True,
    hours_text="Open 24 hours",
    city="Kathmandu",
    address="Kathmandu",
    specialty="Emergency care",
    services_summary="Emergency care",
    phone="+977-01-1234567",
    latitude=27.7172,
    longitude=85.3240,
):
    labels = {
        "general": "General Hospital",
        "specialty": "Specialty Hospital",
        "trauma": "Trauma Center",
        "pharmacy": "Pharmacy",
    }
    return {
        "id": f"{'trauma' if category == 'trauma' else 'hospital'}-{record_id}",
        "name": name,
        "category": category,
        "category_label": labels[category],
        "tags": [category],
        "specialty": specialty,
        "services_summary": services_summary,
        "city": city,
        "address": address,
        "phone": phone,
        "hours_text": hours_text,
        "open_24_7": "24" in hours_text,
        "emergency_available": 1 if emergency_available else 0,
        "emergency_available_flag": emergency_available,
        "emergency_24_7": 1 if category == "trauma" and emergency_available else 0,
        "trauma_level": "General Emergency Trauma" if category == "trauma" else "",
        "lat": latitude,
        "lng": longitude,
    }


class EmergencyFinderRouteTests(unittest.TestCase):
    def setUp(self):
        self.app = create_emergency_finder_app()
        self.client = self.app.test_client()

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_emergency_finder_reflects_active_sort_label(self, search):
        search.return_value = []

        response = self.client.get("/emergencyfinder?sort=name")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Sorted by name (A\u2013Z)", response.get_data(as_text=True))

        response = self.client.get("/emergencyfinder")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Sorted by distance", response.get_data(as_text=True))

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_emergency_finder_shows_the_selected_facility_detail(self, search):
        search.return_value = [
            _emergency_row(
                11,
                "Norvic Hospital",
                address="Thapathali, Kathmandu",
                services_summary="Emergency care, Surgery",
            ),
            _emergency_row(
                12,
                "Patan Hospital",
                address="Lagankhel, Lalitpur",
                services_summary="Emergency care",
            ),
        ]

        response = self.client.get("/emergencyfinder")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)

        self.assertIn('data-detail-target="detail-hospital-11"', html)
        self.assertIn('data-detail-target="detail-hospital-12"', html)
        self.assertRegex(
            html,
            r'<article\s+class="card detail is-active"\s+id="detail-hospital-11"\s+'
            r'data-detail-id="detail-hospital-11"\s+data-detail-panel="detail-hospital-11"\s*>',
        )
        self.assertRegex(
            html,
            r'<article\s+class="card detail"\s+id="detail-hospital-12"\s+'
            r'data-detail-id="detail-hospital-12"\s+data-detail-panel="detail-hospital-12"\s+'
            r'hidden\s*>',
        )
        self.assertIn("js/emergency-finder.js", html)
        self.assertIn(
            'href="/find-care" class="menu-link active" aria-current="page"',
            html,
        )

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_emergency_finder_links_trauma_centers_and_keeps_247_open(self, search):
        search.return_value = [
            _emergency_row(
                53,
                "Bir Trauma Unit",
                category="trauma",
                address="Mahaboudha, Kathmandu",
                specialty="General Emergency Trauma",
                services_summary="",
            )
        ]

        response = self.client.get("/emergencyfinder")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)

        self.assertIn('data-detail-target="detail-trauma-53"', html)
        self.assertIn('href="/hospitalprofile/trauma/53"', html)
        self.assertIn("View trauma center profile", html)
        self.assertIn("Open now", html)
        self.assertIn("1 of 1 emergency facility open now", html)

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_emergency_finder_clamps_invalid_coordinates(self, search):
        search.return_value = [_emergency_row(4, "Test Hospital")]

        response = self.client.get("/emergencyfinder?lat=999&lng=-999&radius=5")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("Location: Kathmandu area", html)
        self.assertIn("Test Hospital", html)

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_emergency_finder_passes_search_filters_to_the_model(self, search):
        search.return_value = [_emergency_row(4, "Test Hospital")]

        response = self.client.get(
            "/emergencyfinder?radius=5&sort=name&q=trauma&city=Lalitpur&open_24_7=1"
        )

        self.assertEqual(response.status_code, 200)
        search.assert_called_once_with(q="trauma", city="Lalitpur", open24=True)
        html = response.get_data(as_text=True)
        self.assertIn("Sorted by name (A\u2013Z)", html)

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_emergency_finder_renders_live_availability(self, search):
        search.return_value = [
            _emergency_row(11, "Norvic Hospital", hours_text="Open 24 hours"),
            _emergency_row(
                12,
                "Evening Clinic",
                emergency_available=True,
                hours_text="",
            ),
        ]

        response = self.client.get("/emergencyfinder")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("1 of 2 emergency facilities open now", html)
        self.assertIn("Open now", html)
        self.assertIn("Closed now", html)
        self.assertRegex(html, r"Checked at \d{1,2}:\d{2} [AP]M NPT")

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_emergency_finder_renders_in_the_shared_portal_shell(self, search):
        search.return_value = [
            _emergency_row(
                4,
                "Test Hospital",
                category="general",
                address="Test address, Kathmandu",
                services_summary="Emergency, Surgery",
            )
        ]

        response = self.client.get("/emergencyfinder?radius=10&sort=distance")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        for marker in (
            'class="portal-shell"',
            'id="portalMenu"',
            'id="portalMenuHandle"',
            'class="top-header"',
            'class="page-footer"',
            "css/portal.css",
            "css/find-care.css",
            "css/emergency-finder.css",
            "js/portal-menu.js",
            "js/emergency-finder.js",
            'id="finderFilterForm"',
            'id="finderLocationNote"',
            'id="useLocationBtn"',
            'id="finderLat"',
            'id="finderLng"',
            'id="facility-hospital-4"',
            'id="detail-hospital-4"',
            'name="type" value="emergency"',
            "Location: Kathmandu area",
            "Sorted by distance",
            "1 emergency facility",
            "Test Hospital",
            "Open 24 hours",
            "View hospital profile",
            "Get directions",
            "Call",
            "href=\"tel:+977011234567\"",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, html)

        self.assertIn(
            'href="/find-care" class="menu-link active" aria-current="page"',
            html,
        )
        self.assertNotIn('class="sidebar"', html)
        self.assertNotIn('class="topbar"', html)
        self.assertNotIn('href="#"', html)

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_emergency_finder_excludes_pharmacies(self, search):
        search.return_value = [
            _emergency_row(4, "Test Hospital", category="general"),
            _emergency_row(
                11,
                "Seven To Seven Pharmacy",
                category="pharmacy",
                emergency_available=True,
                specialty="Pharmacy",
                services_summary="",
            ),
        ]

        response = self.client.get("/emergencyfinder")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("Test Hospital", html)
        self.assertNotIn("Seven To Seven Pharmacy", html)
        self.assertNotIn("/hospitalprofile/11", html)


class EmergencyFacilityModelTests(unittest.TestCase):
    def _fake_db(self):
        hospital = {
            "id": 11,
            "hospital_id": 11,
            "name": "Norvic Hospital",
            "facility_type": "hospital",
            "address": "Thapathali, Kathmandu",
            "city": "Kathmandu",
            "phone": "+977-01-4258554",
            "tags": "Emergency",
            "entrance": "Main gate",
            "hours_badge": "Open 24 hours",
            "services_json": '["Emergency Care", "Surgery"]',
            "distance_km": 1.2,
        }
        trauma = {
            "id": 53,
            "name": "Bir Trauma Unit",
            "facility_type": "hospital",
            "address": "Mahaboudha, Kathmandu",
            "city": "Kathmandu",
            "phone": "+977-01-5321119",
            "specialty": "Emergency care",
            "trauma_level": "General Emergency Trauma",
            "trauma_capability": "general_emergency_trauma",
            "hours_badge": "Open 24 hours",
            "emergency_available": 1,
            "emergency_24_7": 1,
            "verification_status": "verified",
            "source_url": "https://example.com/bir",
            "last_verified": "2026-12-16",
            "latitude": 27.70,
            "longitude": 85.31,
            "distance_km": 0.8,
        }

        class FakeDatabase:
            def __init__(self):
                self.queries = []

            def fetch_all(self, query, params=None):
                self.queries.append((query, params))
                if "FROM hospitals" in query:
                    return [dict(hospital)]
                return [dict(trauma)]

            def close(self):
                pass

        return FakeDatabase()

    def test_get_all_filters_hospitals_adds_trauma_and_clamps_acos(self):
        fake_db = self._fake_db()
        with patch("app.models.facility_model.Database", return_value=fake_db):
            results = FacilityModel.get_all()

        self.assertEqual(
            [facility["name"] for facility in results],
            ["Bir Trauma Unit", "Norvic Hospital"],
        )
        trauma, hospital = results
        self.assertTrue(trauma["is_trauma"])
        self.assertEqual(trauma["radio_id"], "facility-trauma-53")
        self.assertEqual(trauma["detail_id"], "detail-trauma-53")
        self.assertEqual(trauma["hospital_id"], None)
        self.assertEqual(trauma["trauma_id"], 53)
        self.assertEqual(trauma["facility_type"], "Trauma Center")
        self.assertIn("Trauma Center", trauma["tags"])
        self.assertIn("24/7 Emergency Care", trauma["services"])
        self.assertFalse(hospital["is_trauma"])
        self.assertEqual(hospital["radio_id"], "facility-11")
        self.assertEqual(hospital["services"], ["Emergency Care", "Surgery"])
        self.assertEqual(len(fake_db.queries), 2)
        hospital_query, hospital_params = fake_db.queries[0]
        trauma_query, trauma_params = fake_db.queries[1]
        self.assertIn("facility_type = 'hospital'", hospital_query)
        self.assertIn("services AS services_json", hospital_query)
        self.assertNotIn("hospital_services", hospital_query)
        self.assertIn("FROM trauma_centers", trauma_query)
        self.assertIn("LEAST(1.0, GREATEST(-1.0", hospital_query)
        self.assertIn("LEAST(1.0, GREATEST(-1.0", trauma_query)
        self.assertEqual(hospital_params, (27.7172, 85.3240, 27.7172))
        self.assertEqual(trauma_params, (27.7172, 85.3240, 27.7172))

    def test_get_all_filters_by_radius(self):
        fake_db = self._fake_db()
        with patch("app.models.facility_model.Database", return_value=fake_db):
            results = FacilityModel.get_all(radius_km=0.5)

        self.assertEqual(results, [])

    def test_get_all_sorts_by_name_and_assigns_sequential_numbers(self):
        fake_db = self._fake_db()
        with patch("app.models.facility_model.Database", return_value=fake_db):
            results = FacilityModel.get_all(sort="name")

        self.assertEqual(
            [facility["name"] for facility in results],
            ["Bir Trauma Unit", "Norvic Hospital"],
        )
        self.assertEqual([facility["num"] for facility in results], [1, 2])

    def test_get_all_deduplicates_same_name_preferring_trauma(self):
        class DuplicateDatabase:
            def fetch_all(self, query, params=None):
                if "FROM hospitals" in query:
                    return [
                        {
                            "id": 53,
                            "hospital_id": 53,
                            "name": "Bir Trauma Unit",
                            "facility_type": "hospital",
                            "address": "Mahaboudha",
                            "city": "Kathmandu",
                            "phone": "+977-01-5321119",
                            "tags": "",
                            "entrance": "",
                            "hours_badge": "Open 24 hours",
                            "services_json": None,
                            "distance_km": 1.0,
                        }
                    ]
                return [
                    {
                        "id": 53,
                        "name": "Bir Trauma Unit",
                        "facility_type": "hospital",
                        "address": "Mahaboudha",
                        "city": "Kathmandu",
                        "phone": "+977-01-5321119",
                        "specialty": "",
                        "trauma_level": "",
                        "trauma_capability": "general_emergency_trauma",
                        "hours_badge": "Open 24 hours",
                        "emergency_available": 1,
                        "emergency_24_7": 1,
                        "verification_status": "verified",
                        "source_url": "",
                        "last_verified": "",
                        "latitude": 27.7,
                        "longitude": 85.3,
                        "distance_km": 1.0,
                    }
                ]

            def close(self):
                pass

        with patch(
            "app.models.facility_model.Database", return_value=DuplicateDatabase()
        ):
            results = FacilityModel.get_all()

        self.assertEqual(len(results), 1)
        self.assertTrue(results[0]["is_trauma"])


class EmergencyFinderAssetTests(unittest.TestCase):
    def test_emergency_finder_uses_real_open_status(self):
        template = (
            ROOT / "app" / "templates" / "find_care.html"
        ).read_text(encoding="utf-8")
        for token in (
            'id="finderLive"',
            "Live availability",
            "open_count",
            "badge-closed",
            "Open now",
            "Closed now",
            "Checked at",
        ):
            self.assertIn(token, template)
        controller = (
            ROOT / "app" / "controllers" / "find_care_controller.py"
        ).read_text(encoding="utf-8")
        for token in (
            "from app.utils.opening_hours import NEPAL_TZ, is_open_now",
            'bool(row.get("emergency_24_7"))',
            "is_open_now(hours)",
            "open_count=sum(",
        ):
            self.assertIn(token, controller)
        styles = (
            ROOT / "app" / "static" / "css" / "emergency-finder.css"
        ).read_text(encoding="utf-8")
        for token in (".finder-live", ".badge-closed", "finder-live-in"):
            self.assertIn(token, styles)

    def test_detail_panel_and_profile_link_layout_rules(self):
        script = (
            ROOT / "app" / "static" / "js" / "emergency-finder.js"
        ).read_text(encoding="utf-8")
        styles = (
            ROOT / "app" / "static" / "css" / "emergency-finder.css"
        ).read_text(encoding="utf-8")

        for marker in (
            "data-detail-id",
            "data-detail-panel",
            "is-active",
            "panel.hidden = !isActive",
            "getUserLocation",
            "finderFilterForm",
            "useLocationBtn",
            "finderLat",
            "finderLng",
            "requestSubmit",
            "submitFilters",
            'event.key === "Enter"',
            'select, input[type="checkbox"]',
            "dataset.detailTarget",
            "dataset.detailId",
            'classList.toggle("is-active"',
        ):
            with self.subTest(script_marker=marker):
                self.assertIn(marker, script)

        for marker in (
            ".emergency-finder-page",
            ".detail.is-active",
            ".facility:has(input:checked)",
            "@media (max-width: 960px)",
            "@media (max-width: 640px)",
            "prefers-reduced-motion: reduce",
        ):
            with self.subTest(style_marker=marker):
                self.assertIn(marker, styles)

        self.assertNotIn("#f1:checked", styles)
        self.assertNotIn("#detail-1", styles)
        self.assertNotIn(".sidebar", styles)
        self.assertNotIn("body {", styles)


if __name__ == "__main__":
    unittest.main()
