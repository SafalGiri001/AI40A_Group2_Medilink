import re
import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from app.extensions import csrf
from app.routes.emergency_routes import EmergencyRoutes
from app.routes.hospital_routes import HospitalRoutes
from app.routes.profile_routes import ProfileRoutes


ROOT = Path(__file__).resolve().parents[1]


def create_test_app():
    app = Flask(
        "medilink-tests",
        template_folder=str(ROOT / "app" / "templates"),
        static_folder=str(ROOT / "app" / "static"),
    )
    app.secret_key = "test-secret"
    app.config["WTF_CSRF_ENABLED"] = False
    csrf.init_app(app)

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

    # The shared header, footer and menu link to these on every page.
    map_bp = Blueprint("map", __name__)
    map_bp.add_url_rule("/map", "facility_map", lambda: "map")
    map_bp.add_url_rule("/hospitalsearch", "hospital_search", lambda: "hospitalsearch")
    app.register_blueprint(map_bp)

    for name, rule, endpoint in (
        ("calendar", "/calendar", "index"),
        ("doctors", "/doctors", "search"),
        ("prescriptions", "/prescription-checker", "checker"),
        ("prescription_records", "/prescriptions", "dashboard"),
        ("dashboard", "/dashboard", "dashboard"),
        ("health_history", "/health-history", "index"),
        ("medicine_reminder", "/medicine-reminder", "index"),
        ("vault", "/vault", "vault"),
        ("feedback", "/feedback", "index"),
    ):
        bp = Blueprint(name, __name__)
        bp.add_url_rule(rule, endpoint, lambda: name)
        if name == "map":
            bp.add_url_rule("/hospitalsearch", "hospital_search", lambda: "hospitalsearch")
        app.register_blueprint(bp)

    for routes_class in (ProfileRoutes, EmergencyRoutes, HospitalRoutes):
        routes = routes_class()
        routes.register()
        app.register_blueprint(routes.bp)

    return app


class ScopedFeatureTests(unittest.TestCase):
    def setUp(self):
        self.app = create_test_app()
        self.client = self.app.test_client()

    def test_profile_requires_a_server_session(self):
        response = self.client.get("/profile")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    @patch("app.controllers.profile_controller.UserModel")
    def test_profile_updates_the_current_user(self, user_model_class):
        user_model = user_model_class.return_value
        user_model.email_exists.return_value = False
        with self.client.session_transaction() as session:
            session["user_id"] = 7

        response = self.client.post(
            "/profile",
            data={
                "name": "Asha Rai",
                "email": "asha@example.com",
                "dob": "1995-04-12",
                "phone": "+977 9812345678",
                "address": "Lalitpur",
            },
        )

        self.assertEqual(response.status_code, 302)
        user_model.email_exists.assert_called_once_with(exclude_id=7)
        user_model.update_profile.assert_called_once_with(7)

    @patch("app.controllers.profile_controller.UserModel")
    def test_profile_rejects_invalid_values(self, user_model_class):
        with self.client.session_transaction() as session:
            session["user_id"] = 7

        response = self.client.post(
            "/profile",
            data={
                "name": "",
                "email": "not-an-email",
                "dob": "2099-01-01",
                "phone": "abc",
                "address": "",
            },
        )

        self.assertEqual(response.status_code, 400)
        user_model_class.return_value.email_exists.assert_not_called()
        user_model_class.return_value.update_profile.assert_not_called()

    @patch("app.controllers.emergency_controller.FacilityModel.get_all")
    def test_emergency_finder_passes_filters_to_the_model(self, get_all):
        get_all.return_value = []

        response = self.client.get("/emergencyfinder?radius=5&sort=name")

        self.assertEqual(response.status_code, 200)
        get_all.assert_called_once_with(
            radius_km=5,
            sort="name",
            latitude=27.7172,
            longitude=85.3240,
        )

    @patch("app.controllers.emergency_controller.FacilityModel.get_all")
    def test_emergency_finder_renders_in_the_shared_portal_shell(self, get_all):
        get_all.return_value = [
            {
                "hospital_id": 4,
                "num": 1,
                "radio_id": "facility-4",
                "detail_id": "detail-4",
                "name": "Test Hospital",
                "facility_type": "hospital",
                "address": "Test address, Kathmandu",
                "tags": "Emergency · Surgery",
                "entrance": "Emergency entrance on the east side.",
                "hours_badge": "Open 24 hours",
                "services": ["Emergency", "Surgery"],
                "distance_km": 2.46,
                "drive_mins": 7,
                "phone": "+977-01-1234567",
            }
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
            "css/emergency-finder.css",
            "js/portal-menu.js",
            "js/emergency-finder.js",
            'id="finderFilterForm"',
            'id="finderLocationNote"',
            'id="useLocationBtn"',
            'id="finderLat"',
            'id="finderLng"',
            'id="facility-4"',
            'id="detail-4"',
            "Location: Kathmandu area",
            "Sorted by distance",
            "1 facility nearby",
            "Test Hospital",
            "Open 24 hours",
            "View hospital profile",
            "Get directions",
            "View profile",
            "href=\"tel:+977011234567\"",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, html)

        self.assertIn(
            'href="/emergencyfinder" class="menu-link active" aria-current="page"',
            html,
        )
        self.assertNotIn('class="sidebar"', html)
        self.assertNotIn('class="topbar"', html)
        self.assertNotIn('href="#"', html)

    @patch("app.controllers.emergency_controller.FacilityModel.get_all")
    def test_emergency_finder_uses_supplied_coordinates(self, get_all):
        get_all.return_value = []

        response = self.client.get("/emergencyfinder?lat=27.7&lng=85.3")

        self.assertEqual(response.status_code, 200)
        get_all.assert_called_once_with(
            radius_km=None,
            sort="distance",
            latitude=27.7,
            longitude=85.3,
        )
        html = response.get_data(as_text=True)
        self.assertIn("Distances from your location", html)
        self.assertIn('value="27.7"', html)
        self.assertIn('value="85.3"', html)

    @patch("app.controllers.hospital_controller.HospitalModel.get_by_id")
    @patch("app.controllers.emergency_controller.FacilityModel.get_all")
    def test_emergency_finder_view_profile_opens_selected_hospital(
        self, get_all, get_by_id
    ):
        get_all.return_value = [
            {
                "hospital_id": 4,
                "num": 1,
                "radio_id": "facility-4",
                "detail_id": "detail-4",
                "name": "Clicked Hospital",
                "facility_type": "hospital",
                "address": "Lalitpur",
                "tags": "Emergency",
                "entrance": "",
                "hours_badge": "Open 24 hours",
                "services": ["Emergency"],
                "distance_km": 1.2,
                "drive_mins": 4,
                "phone": "+977-01-1234567",
            }
        ]
        get_by_id.return_value = {
            "id": 4,
            "name": "Clicked Hospital",
            "facility_type": "hospital",
            "city": "Kathmandu",
            "overview": "Selected hospital overview.",
            "address": "Lalitpur",
            "latitude": 27.67,
            "longitude": 85.32,
            "phone": "+977-01-1234567",
            "opd_hours": "8-5",
            "er_hours": "Open 24 hours",
            "emergency_phone": "+977-01-9111111",
            "departments": [],
            "facilities": [],
        }

        finder_response = self.client.get("/emergencyfinder")

        self.assertEqual(finder_response.status_code, 200)
        finder_html = finder_response.get_data(as_text=True)
        self.assertIn('href="/hospitalprofile/4"', finder_html)

        profile_response = self.client.get("/hospitalprofile/4")

        self.assertEqual(profile_response.status_code, 200)
        get_by_id.assert_called_once_with(4)
        profile_html = profile_response.get_data(as_text=True)
        self.assertIn("Clicked Hospital", profile_html)
        self.assertIn("Selected hospital overview.", profile_html)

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
    def test_hospital_profile_renders_photo_from_static_assets(self, get_by_id):
        get_by_id.return_value = {
            "id": 4,
            "name": "Test Hospital",
            "facility_type": "hospital",
            "city": "Kathmandu",
            "overview": "Overview",
            "address": "Test address",
            "phone": "123",
            "opd_hours": "8-5",
            "er_hours": "24 hours",
            "emergency_phone": "911",
            "photo": "images/hospitals/norvic-international-hospital.jpg",
            "departments": [],
            "facilities": [],
        }

        response = self.client.get("/hospitalprofile/4")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn(
            'class="hospital-cover hospital-cover-photo"',
            html,
        )
        self.assertIn(
            'src="/static/images/hospitals/norvic-international-hospital.jpg"',
            html,
        )
        self.assertIn('alt="Photo of Test Hospital"', html)
        self.assertNotIn('class="hospital-cover" aria-hidden="true"', html)

    @patch("app.controllers.hospital_controller.HospitalModel.get_by_id")
    def test_hospital_profile_renders_in_the_shared_portal_shell(self, get_by_id):
        get_by_id.return_value = {
            "id": 4,
            "name": "Test Hospital",
            "facility_type": "hospital",
            "city": "Kathmandu",
            "overview": "A multidisciplinary hospital.",
            "address": "Test address, Kathmandu",
            "latitude": 27.7172,
            "longitude": 85.3240,
            "phone": "+977-01-1234567",
            "opd_hours": "Sun-Fri, 8:00 AM - 5:00 PM",
            "er_hours": "Open 24 hours",
            "emergency_phone": "+977-01-9111111",
            "departments": [
                {
                    "name": "Emergency & Trauma",
                    "tags": "24/7 triage",
                    "doctor": "Duty Medical Officer",
                    "role": "Emergency Department",
                }
            ],
            "facilities": [
                {"name": "Pharmacy", "desc": "Prescription medicines available"}
            ],
        }

        response = self.client.get("/hospitalprofile/4")

        self.assertEqual(response.status_code, 200)
        get_by_id.assert_called_once_with(4)
        html = response.get_data(as_text=True)
        for marker in (
            'class="portal-shell"',
            'id="portalMenu"',
            'id="portalMenuHandle"',
            'class="top-header"',
            'class="page-footer"',
            "css/portal.css",
            "css/hp_style.css",
            "js/portal-menu.js",
            "Emergency &amp; Trauma",
            "Duty Medical Officer",
            "Pharmacy",
            "Prescription medicines available",
            "Sun-Fri, 8:00 AM - 5:00 PM",
            'href="tel:+977011234567"',
            'href="tel:+977019111111"',
            "Open in Navigation",
            "Find nearby emergency care",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, html)

        self.assertIn('href="/emergencyfinder"', html)
        self.assertIn('href="/hospitalsearch"', html)
        self.assertNotIn('href="/hospitalprofile" class="menu-link', html)
        self.assertNotIn('class="sidebar"', html)
        self.assertNotIn('class="topbar"', html)
        self.assertNotIn('href="#"', html)

        navigation_link = re.search(
            r'<a\s+href="([^"]+)"\s+class="btn-directions"\s*>',
            html,
        )
        self.assertIsNotNone(navigation_link)
        href = navigation_link.group(1).replace("&amp;", "&")
        self.assertTrue(href.startswith("/map?"), href)
        self.assertIn("lat=27.7172", href)
        self.assertIn("lng=85.324", href)
        self.assertIn("q=Test", href)
        self.assertNotIn("google.com/maps", html)

    @patch("app.controllers.hospital_controller.HospitalModel.get_default")
    def test_default_hospital_profile_renders_empty_states(self, get_default):
        get_default.return_value = {
            "id": 1,
            "name": "Default Hospital",
            "facility_type": "hospital",
            "city": "Lalitpur",
            "overview": None,
            "address": None,
            "phone": None,
            "opd_hours": None,
            "er_hours": None,
            "emergency_phone": None,
            "departments": [],
            "facilities": [],
        }

        response = self.client.get("/hospitalprofile")

        self.assertEqual(response.status_code, 200)
        get_default.assert_called_once_with()
        html = response.get_data(as_text=True)
        self.assertIn("Default Hospital", html)
        self.assertIn("Overview not available yet.", html)
        self.assertIn("Department details are not listed", html)
        self.assertIn("Facility details are not listed", html)
        self.assertIn("Contact local emergency services", html)
        self.assertIn('class="hospital-cover" aria-hidden="true"', html)
        self.assertNotIn("hospital-cover-photo", html)

    @patch("app.controllers.hospital_controller.HospitalModel.get_by_id")
    def test_pharmacy_profile_returns_not_found(self, get_by_id):
        get_by_id.return_value = {
            "id": 124,
            "name": "Life Style Medical Hall",
            "facility_type": "pharmacy",
            "city": "Kathmandu",
            "overview": "Life Style Medical Hall is a pharmacy in Lazimpat, Kathmandu.",
            "address": "Lazimpat, Kathmandu",
            "latitude": 27.723039,
            "longitude": 85.321198,
            "phone": "+977 9851058502",
            "hours_badge": "Open daily, 7:30 AM - 8:30 PM",
            "opd_hours": "Open daily, 7:30 AM - 8:30 PM",
            "er_hours": "Not applicable (pharmacy)",
            "emergency_phone": None,
            "departments": [],
            "facilities": [],
        }

        response = self.client.get("/hospitalprofile/124")

        self.assertEqual(response.status_code, 404)
        get_by_id.assert_called_once_with(124)

    @patch("app.controllers.emergency_controller.FacilityModel.get_all")
    def test_emergency_finder_hides_profile_links_for_pharmacies(self, get_all):
        get_all.return_value = [
            {
                "hospital_id": 4,
                "num": 1,
                "radio_id": "facility-4",
                "detail_id": "detail-4",
                "name": "Test Hospital",
                "facility_type": "hospital",
                "address": "Test address, Kathmandu",
                "tags": "Emergency",
                "entrance": "",
                "hours_badge": "Open 24 hours",
                "services": ["Emergency"],
                "distance_km": 1.2,
                "drive_mins": 4,
                "phone": "+977-01-1234567",
            },
            {
                "hospital_id": 11,
                "num": 2,
                "radio_id": "facility-11",
                "detail_id": "detail-11",
                "name": "Seven To Seven Pharmacy",
                "facility_type": "pharmacy",
                "address": "Sinamangal, Kathmandu",
                "tags": "Pharmacy",
                "entrance": "",
                "hours_badge": "Open 24 hours",
                "services": [],
                "distance_km": 2.4,
                "drive_mins": 7,
                "phone": "+977-01-4112233",
            },
        ]

        response = self.client.get("/emergencyfinder")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('href="/hospitalprofile/4"', html)
        self.assertIn("View hospital profile", html)
        self.assertNotIn("/hospitalprofile/11", html)
        self.assertIn("Seven To Seven Pharmacy", html)
        self.assertIn("Get directions", html)


class FacilityPageAssetTests(unittest.TestCase):
    def setUp(self):
        self.emergency_script = (
            ROOT / "app" / "static" / "js" / "emergency-finder.js"
        ).read_text(encoding="utf-8")
        self.emergency_styles = (
            ROOT / "app" / "static" / "css" / "emergency-finder.css"
        ).read_text(encoding="utf-8")
        self.profile_styles = (
            ROOT / "app" / "static" / "css" / "hp_style.css"
        ).read_text(encoding="utf-8")

    def test_emergency_finder_script_syncs_detail_panel_and_location(self):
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
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.emergency_script)

    def test_emergency_finder_styles_are_scoped_and_keep_selected_detail_visible(self):
        for marker in (
            ".emergency-finder-page",
            ".detail.is-active",
            ".facility:has(input:checked)",
            "@media (max-width: 960px)",
            "@media (max-width: 640px)",
            "prefers-reduced-motion: reduce",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.emergency_styles)

        self.assertNotIn("#f1:checked", self.emergency_styles)
        self.assertNotIn("#detail-1", self.emergency_styles)
        self.assertNotIn(".sidebar", self.emergency_styles)
        self.assertNotIn("body {", self.emergency_styles)

    def test_hospital_profile_styles_are_scoped_and_responsive(self):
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
                self.assertIn(marker, self.profile_styles)

        self.assertNotIn(".sidebar", self.profile_styles)
        self.assertNotRegex(self.profile_styles, r"(?m)^body\s*\{")

    def test_shared_header_and_homepage_only_promote_emergency_finder(self):
        header = (
            ROOT / "app" / "templates" / "partials" / "site_header.html"
        ).read_text(encoding="utf-8")
        homepage = (
            ROOT / "app" / "templates" / "homepage.html"
        ).read_text(encoding="utf-8")

        for source in (header, homepage):
            with self.subTest(source=source[:40]):
                self.assertIn("url_for('emergency.emergency_finder')", source)
                self.assertNotIn("url_for('hospital.profile')", source)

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
