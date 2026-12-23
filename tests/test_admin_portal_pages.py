import re
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from app.extensions import csrf, limiter
from app.routes.admin_routes import AdminRoutes
from app.routes.dashboard_routes import DashboardRoutes


ROOT = Path(__file__).resolve().parents[1]
ADMIN_PAGES = (
    "/admin/users",
    "/admin/healthcare",
    "/admin/map",
    "/admin/emergency",
    "/admin/reviews",
    "/admin/profile",
)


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
                ("/contact", "contact", "contact"),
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
    app.register_blueprint(
        _stub_blueprint(
            "emergency",
            [("/emergency-support", "emergency_support", "emergency-support")],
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

    def _configure_empty_dashboard(
        self,
        user_model_class,
        doctor_model_class,
        facility_model_class,
        contact_model_class,
        feedback_model_class,
    ):
        user_model_class.return_value.count_all.return_value = 0
        user_model_class.return_value.find_all.return_value = []
        doctor_model_class.return_value.count_all.return_value = 0
        doctor_model_class.return_value.search.return_value = []
        doctor_model_class.return_value.admin_reviews.return_value = []
        facility_model_class.return_value.find_all_facilities.return_value = []
        contact_model_class.return_value.count_all.return_value = 0
        contact_model_class.return_value.find_all.return_value = []
        feedback_model_class.STATUS_LABELS = {
            "new": "New",
            "reviewed": "Reviewed",
            "resolved": "Resolved",
        }
        feedback_model_class.return_value.find_all.return_value = []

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

    @patch("app.controllers.admin_controller.FeedbackModel")
    @patch("app.controllers.admin_controller.EmergencyContactModel")
    @patch("app.controllers.admin_controller.FacilityModel")
    @patch("app.controllers.admin_controller.DoctorModel")
    @patch("app.controllers.admin_controller.UserModel")
    def test_admin_users_tab_renders_live_accounts(
        self,
        user_model_class,
        doctor_model_class,
        facility_model_class,
        contact_model_class,
        feedback_model_class,
    ):
        self._configure_empty_dashboard(
            user_model_class,
            doctor_model_class,
            facility_model_class,
            contact_model_class,
            feedback_model_class,
        )
        user_model_class.return_value.count_all.return_value = 3
        user_model_class.return_value.find_all.return_value = [
            {
                "name": "Bikash Thapa",
                "email": "bikash@example.com",
                "role": "user",
                "created_at": None,
            },
            {
                "name": "Asha Rai",
                "email": "asha@example.com",
                "role": "admin",
                "created_at": datetime(2026, 12, 16, 10, 0),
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

    @patch("app.controllers.admin_controller.FeedbackModel")
    @patch("app.controllers.admin_controller.EmergencyContactModel")
    @patch("app.controllers.admin_controller.FacilityModel")
    @patch("app.controllers.admin_controller.DoctorModel")
    @patch("app.controllers.admin_controller.UserModel")
    def test_admin_healthcare_tab_renders_live_facilities_and_doctors(
        self,
        user_model_class,
        doctor_model_class,
        facility_model_class,
        contact_model_class,
        feedback_model_class,
    ):
        self._configure_empty_dashboard(
            user_model_class,
            doctor_model_class,
            facility_model_class,
            contact_model_class,
            feedback_model_class,
        )
        facility_model_class.return_value.find_all_facilities.return_value = [
            {
                "type": "hospital",
                "typeLabel": "Hospital",
                "name": "Bir Hospital",
                "address": "Kantipath",
                "city": "Kathmandu",
                "phone": "01-4221119",
                "hours": "Open 24 hours",
            },
            {
                "type": "hospital",
                "typeLabel": "Hospital",
                "name": "Patan Hospital",
                "address": "Lagankhel",
                "city": "Lalitpur",
                "phone": "01-5522299",
                "hours": "Open 24 hours",
            },
            {
                "type": "trauma",
                "typeLabel": "Trauma Center",
                "name": "Bhaktapur Trauma Unit",
                "address": "Durban Square",
                "city": "Bhaktapur",
                "phone": "01-6613000",
                "hours": "Emergency hours",
            },
            {
                "type": "pharmacy",
                "typeLabel": "Pharmacy",
                "name": "Everest Pharmacy",
                "address": "Baneshwor",
                "city": "Kathmandu",
                "phone": "01-4111000",
                "hours": "Open daily, 7 AM - 9 PM",
            },
        ]
        doctor_model_class.return_value.search.return_value = [
            {
                "full_name": "Dr. Anita Sharma",
                "short_name": "A. Sharma",
                "specialty": "Cardiology",
                "hospital_name": "Bir Hospital",
                "qualification": "MD, DM",
                "rating": 4.8,
                "review_count": 12,
                "experience_years": 10,
                "opd_fee_usd": 15,
                "opd_fee_npr": 2000,
                "available": True,
            },
            {
                "full_name": "Dr. Rajesh Karki",
                "short_name": "R. Karki",
                "specialty": "Orthopedics",
                "hospital_name": "Patan Hospital",
                "qualification": "MS",
                "rating": 4.5,
                "review_count": 8,
                "experience_years": 7,
                "opd_fee_usd": 12,
                "opd_fee_npr": 1600,
                "available": False,
            },
        ]
        self._login_as_admin()

        response = self.client.get("/admin/healthcare")

        self.assertEqual(response.status_code, 200)
        html = response.data.decode()
        self.assertRegex(html, r"Hospitals</p>\s*<h2>2</h2>")
        self.assertRegex(html, r"Pharmacies</p>\s*<h2>1</h2>")
        self.assertRegex(html, r"Trauma Centers</p>\s*<h2>1</h2>")
        self.assertRegex(html, r"Registered Doctors</p>\s*<h2>2</h2>")
        self.assertIn("Bir Hospital", html)
        self.assertIn("Patan Hospital", html)
        self.assertIn("Bhaktapur Trauma Unit", html)
        self.assertIn("Everest Pharmacy", html)
        self.assertIn("Dr. Anita Sharma", html)
        self.assertIn("Cardiology", html)
        self.assertIn("Dr. Rajesh Karki", html)
        self.assertIn("Unavailable", html)
        doctor_model_class.return_value.search.assert_called_once_with("", "")
        for fake in (
            "114 Hospitals",
            "22 Trauma Centers",
            "12 Community Clinics",
            "348 Registered Doctors",
            "Tribhuvan University Teaching Hospital",
        ):
            self.assertNotIn(fake, html)

    @patch("app.controllers.admin_controller.FeedbackModel")
    @patch("app.controllers.admin_controller.EmergencyContactModel")
    @patch("app.controllers.admin_controller.FacilityModel")
    @patch("app.controllers.admin_controller.DoctorModel")
    @patch("app.controllers.admin_controller.UserModel")
    def test_admin_emergency_tab_renders_live_contacts_and_counts(
        self,
        user_model_class,
        doctor_model_class,
        facility_model_class,
        contact_model_class,
        feedback_model_class,
    ):
        self._configure_empty_dashboard(
            user_model_class,
            doctor_model_class,
            facility_model_class,
            contact_model_class,
            feedback_model_class,
        )
        contact_model_class.return_value.count_all.return_value = 2
        contact_model_class.return_value.find_all.return_value = [
            {
                "category": "Ambulance",
                "title": "Nepal Ambulance Service",
                "description": "24/7 emergency ambulance dispatch",
                "phone": "102",
            },
            {
                "category": "Police",
                "title": "Police Emergency",
                "description": "National police emergency line",
                "phone": "100",
            },
        ]
        facility_model_class.return_value.find_all_facilities.return_value = [
            {"type": "hospital"},
            {"type": "hospital"},
            {"type": "trauma"},
            {"type": "pharmacy"},
        ]
        self._login_as_admin()

        response = self.client.get("/admin/emergency")

        self.assertEqual(response.status_code, 200)
        html = response.data.decode()
        self.assertRegex(html, r"Emergency Contacts</p>\s*<h2>2</h2>")
        self.assertRegex(html, r"Trauma Centers</p>\s*<h2>1</h2>")
        self.assertRegex(html, r"Hospitals</p>\s*<h2>2</h2>")
        self.assertRegex(html, r"Pharmacies</p>\s*<h2>1</h2>")
        self.assertIn("Nepal Ambulance Service", html)
        self.assertIn("24/7 emergency ambulance dispatch", html)
        self.assertIn("Police Emergency", html)
        self.assertIn("Not enabled yet", html)
        for fake in (
            "4,820",
            "99.4%",
            "1.2s",
            "showToast",
            "Ambulance dispatch (102)",
            "Average response time: 14 mins",
            "Active emergency ambulances connected: 42",
            "Emergency First-Aid Guides Content Manager",
            "Generate Test QR Profile",
            "Audit QR Access Tokens",
        ):
            self.assertNotIn(fake, html)

    @patch("app.controllers.admin_controller.FeedbackModel")
    @patch("app.controllers.admin_controller.EmergencyContactModel")
    @patch("app.controllers.admin_controller.FacilityModel")
    @patch("app.controllers.admin_controller.DoctorModel")
    @patch("app.controllers.admin_controller.UserModel")
    def test_admin_dashboard_tabs_share_chrome_navigation_and_active_state(
        self,
        user_model_class,
        doctor_model_class,
        facility_model_class,
        contact_model_class,
        feedback_model_class,
    ):
        self._configure_empty_dashboard(
            user_model_class,
            doctor_model_class,
            facility_model_class,
            contact_model_class,
            feedback_model_class,
        )
        self._login_as_admin("Safal Giri")

        active_labels = {
            "/admin": "Dashboard",
            "/admin/healthcare": "Hospitals &amp; Doctors",
            "/admin/map": "Map &amp; Navigation",
            "/admin/users": "Users &amp; Records",
            "/admin/reviews": "Reviews &amp; Feedback",
            "/admin/emergency": "Emergency &amp; QR",
            "/admin/profile": "Admin Profile",
        }
        for path, active_label in active_labels.items():
            with self.subTest(path=path):
                response = self.client.get(path)

                self.assertEqual(response.status_code, 200)
                html = response.data.decode()
                self.assertIn('class="admin-sidebar"', html)
                self.assertIn('class="admin-brand"', html)
                self.assertIn("Admin Console", html)
                self.assertIn(
                    'class="admin-avatar" aria-hidden="true">SG</span>', html
                )
                self.assertIn("<strong>Safal Giri</strong>", html)
                self.assertRegex(
                    html,
                    r'class="admin-nav-link active" aria-current="page">\s*'
                    r'<i[^>]*></i>\s*<span>' + re.escape(active_label) + r"</span>",
                )
                for link in (
                    "/admin",
                    "/admin/healthcare",
                    "/admin/map",
                    "/admin/users",
                    "/admin/reviews",
                    "/admin/emergency",
                    "/admin/profile",
                ):
                    self.assertIn(f'href="{link}"', html)
                for legacy_link in (
                    'href="/admin/hospitals"',
                    'href="/dashboard?tab=overview"',
                    'href="/dashboard?tab=healthcare"',
                    'href="/dashboard?tab=users"',
                    'href="/dashboard?tab=reviews"',
                    'href="/dashboard?tab=emergency"',
                ):
                    self.assertNotIn(legacy_link, html)
                self.assertIn('class="admin-console-footer"', html)
                self.assertIn("&copy; 2026 MediLink. All rights reserved.", html)
                self.assertIn("data-theme-toggle", html)
                self.assertIn("css/ap_style.css", html)
                self.assertIn("css/admin-portal.css", html)
                self.assertIn("css/admin-console.css", html)
                self.assertIn("js/admin-portal.js", html)
                self.assertNotIn("js/style.js", html)
                for retired in (
                    "medibot.html",
                    "MediBot Logs",
                    "users.html",
                    "hospital.html",
                    "overview.html",
                    "emergency.html",
                    "showToast",
                    "swapLogo",
                    "renderFallbackCrest",
                    "openModal",
                    "saveProvider",
                    "addProvider",
                    "logoInput",
                    "onclick=",
                    "<style",
                ):
                    self.assertNotIn(retired, html)

        self.assertEqual(self.client.get("/admin/medibot").status_code, 404)

    @patch("app.controllers.admin_controller.FeedbackModel")
    @patch("app.controllers.admin_controller.EmergencyContactModel")
    @patch("app.controllers.admin_controller.FacilityModel")
    @patch("app.controllers.admin_controller.DoctorModel")
    @patch("app.controllers.admin_controller.UserModel")
    def test_admin_overview_renders_live_stats_and_shared_table(
        self,
        user_model_class,
        doctor_model_class,
        facility_model_class,
        contact_model_class,
        feedback_model_class,
    ):
        self._configure_empty_dashboard(
            user_model_class,
            doctor_model_class,
            facility_model_class,
            contact_model_class,
            feedback_model_class,
        )
        user_model_class.return_value.count_all.return_value = 3
        user_model_class.return_value.find_all.return_value = [
            {
                "name": "Asha Rai",
                "email": "asha@example.com",
                "role": "admin",
                "created_at": None,
            }
        ]
        doctor_model_class.return_value.count_all.return_value = 7
        contact_model_class.return_value.count_all.return_value = 4
        facility_model_class.return_value.find_all_facilities.return_value = [
            {"type": "hospital"},
            {"type": "hospital"},
            {"type": "trauma"},
            {"type": "pharmacy"},
        ]
        self._login_as_admin()

        response = self.client.get("/admin")

        self.assertEqual(response.status_code, 200)
        html = response.data.decode()
        self.assertRegex(html, r"Total Users</p>\s*<h2>3</h2>")
        self.assertRegex(html, r"Hospitals</p>\s*<h2>2</h2>")
        self.assertRegex(html, r"Doctors</p>\s*<h2>7</h2>")
        self.assertIn("Asha Rai", html)
        self.assertIn("status-badge status-admin", html)
        self.assertIn('class="admin-table-wrap"', html)
        self.assertIn('class="admin-table"', html)
        self.assertIn('class="platform-chart"', html)
        self.assertNotIn("table-container", html)
        self.assertNotIn('<span class="active">', html)
        self.assertNotIn("Monthly activity tracking is not available yet.", html)
        self.assertNotIn("2,480", html)
        self.assertNotIn("Aarav Sharma", html)


class AdminPortalTemplateHygieneTests(unittest.TestCase):
    TEMPLATE_DIR = ROOT / "app" / "templates"
    PAGE_TEMPLATES = (
        "admin/overview.html",
        "admin/healthcare.html",
        "admin/map.html",
        "admin/users.html",
        "admin/reviews.html",
        "admin/emergency.html",
        "admin/profile.html",
    )
    PARTIAL_TEMPLATES = (
        "partials/admin_nav.html",
        "partials/admin_overview.html",
        "partials/admin_healthcare.html",
        "partials/admin_map.html",
        "partials/admin_users.html",
        "partials/admin_reviews.html",
        "partials/admin_emergency.html",
    )
    RETIRED_TOKENS = (
        "<style",
        "onclick=",
        "showToast",
        "swapLogo",
        "renderFallbackCrest",
        "openModal",
        "saveProvider",
        "addProvider",
        "logoInput",
        "medibot",
    )

    def test_admin_shell_and_pages_use_dedicated_console_layout(self):
        shell = (self.TEMPLATE_DIR / "admin_base.html").read_text(
            encoding="utf-8"
        )
        self.assertTrue(shell.startswith('{% extends "base.html" %}'))
        self.assertIn('{% include "partials/admin_nav.html" %}', shell)
        self.assertIn("css/ap_style.css", shell)
        self.assertIn("css/admin-portal.css", shell)
        self.assertIn("css/admin-console.css", shell)
        self.assertIn("js/admin-portal.js", shell)
        self.assertIn('class="admin-sidebar"', shell)
        self.assertIn('class="admin-topbar"', shell)
        self.assertIn('class="admin-user-dropdown"', shell)
        self.assertNotIn("js/style.js", shell)
        self.assertNotIn('partials/site_header.html', shell)
        self.assertNotIn('partials/site_footer.html', shell)
        self.assertNotIn('href="#"', shell)
        for retired in self.RETIRED_TOKENS:
            self.assertNotIn(retired, shell)

        for template_name in self.PAGE_TEMPLATES:
            with self.subTest(template=template_name):
                text = (self.TEMPLATE_DIR / template_name).read_text(
                    encoding="utf-8"
                )
                self.assertTrue(text.startswith('{% extends "admin_base.html" %}'))
                self.assertIn("{% block admin_content %}", text)
                for retired in self.RETIRED_TOKENS:
                    self.assertNotIn(retired, text)

        for template_name in self.PARTIAL_TEMPLATES:
            with self.subTest(partial=template_name):
                text = (self.TEMPLATE_DIR / template_name).read_text(
                    encoding="utf-8"
                )
                for retired in self.RETIRED_TOKENS:
                    self.assertNotIn(retired, text)

    def test_shared_admin_assets_contain_no_prototype_handlers(self):
        css = (ROOT / "app" / "static" / "css" / "admin-portal.css").read_text(
            encoding="utf-8"
        )
        console_css = (
            ROOT / "app" / "static" / "css" / "admin-console.css"
        ).read_text(encoding="utf-8")
        js = (ROOT / "app" / "static" / "js" / "admin-portal.js").read_text(
            encoding="utf-8"
        )
        ap_style = (ROOT / "app" / "static" / "css" / "ap_style.css").read_text(
            encoding="utf-8"
        )
        nav = (
            self.TEMPLATE_DIR / "partials" / "admin_nav.html"
        ).read_text(encoding="utf-8")

        for selector in (
            ".admin-sidebar",
            ".admin-topbar",
            ".admin-nav-link",
            ".admin-avatar",
            ".admin-user-dropdown",
            ".admin-profile-hero",
        ):
            self.assertIn(selector, console_css)

        for selector in (
            ".admin-table",
            ".filter-pill",
            ".status-badge",
            ".admin-search",
        ):
            self.assertIn(selector, css)

        for token in (
            "var(--bg-page)",
            "var(--text-primary)",
            "var(--brand-blue)",
            "var(--bg-surface)",
            "var(--radius-md)",
            "var(--shadow-card)",
            ".header-brand",
        ):
            self.assertIn(token, ap_style)

        for token in (
            "data-filter-input",
            "data-category-filter",
            "setupCurrentDate",
            "setupSidebar",
            "setupUserMenu",
        ):
            self.assertIn(token, js)
        self.assertNotIn("showToast", js)
        self.assertNotIn("openModal", js)
        self.assertNotIn("swapLogo", js)

        for endpoint in (
            "admin.admin",
            "admin.healthcare",
            "admin.map",
            "admin.users",
            "admin.reviews",
            "admin.emergency",
            "admin.profile",
        ):
            self.assertIn(f"url_for('{endpoint}')", nav)
        self.assertNotIn("medibot", nav)

    def test_admin_icon_rules_style_lucide_svg_output(self):
        css = (ROOT / "app" / "static" / "css" / "admin-portal.css").read_text(
            encoding="utf-8"
        )
        self.assertIn(".admin-search i,\n.admin-search svg {", css)
        self.assertIn("top: 50%;\n    transform: translateY(-50%);", css)
        self.assertIn(".readonly-note i,\n.readonly-note svg {", css)

    def test_stat_card_icons_use_soft_tile_and_mobile_hides_only_name(self):
        css = (ROOT / "app" / "static" / "css" / "ap_style.css").read_text(
            encoding="utf-8"
        )
        self.assertRegex(
            css,
            r"\.card-icon\s*\{[^}]*display:\s*inline-flex;[^}]*width:\s*40px;[^}]*height:\s*40px;",
        )
        self.assertIn(".card-icon svg {", css)
        self.assertIn(".admin > span {", css)

    def test_overview_table_uses_shared_admin_table_styles(self):
        overview = (
            self.TEMPLATE_DIR / "partials" / "admin_overview.html"
        ).read_text(encoding="utf-8")
        self.assertIn('<div class="admin-table-wrap">', overview)
        self.assertIn('<table class="admin-table">', overview)
        self.assertNotIn("table-container", overview)
        admin_css = (
            ROOT / "app" / "static" / "css" / "admin-portal.css"
        ).read_text(encoding="utf-8")
        self.assertIn(".admin-table td {", admin_css)
        ap_style = (
            ROOT / "app" / "static" / "css" / "ap_style.css"
        ).read_text(encoding="utf-8")
        for legacy in (".table-container", "\n.active {", "\n.pending {"):
            self.assertNotIn(legacy, ap_style)

    def test_admin_toolbar_controls_share_height_and_alignment(self):
        css = (ROOT / "app" / "static" / "css" / "admin-portal.css").read_text(
            encoding="utf-8"
        )
        self.assertRegex(
            css,
            r"\.admin-search input\s*\{[^}]*height:\s*40px;[^}]*padding:\s*0 12px 0 38px;",
        )
        self.assertRegex(
            css,
            r"\.filter-pill\s*\{[^}]*display:\s*inline-flex;[^}]*min-height:\s*40px;[^}]*padding:\s*0 14px;",
        )
        self.assertRegex(
            css,
            r"\.admin-toolbar > \.result-count\s*\{[^}]*display:\s*inline-flex;[^}]*align-items:\s*center;[^}]*min-height:\s*40px;",
        )

    def test_filter_counts_use_singular_and_plural_labels(self):
        js = (ROOT / "app" / "static" / "js" / "admin-portal.js").read_text(
            encoding="utf-8"
        )
        self.assertIn("dataset.filterSingular", js)
        self.assertIn("dataset.filterPlural", js)
        for partial in (
            "admin_users.html",
            "admin_healthcare.html",
            "admin_emergency.html",
        ):
            with self.subTest(partial=partial):
                text = (
                    self.TEMPLATE_DIR / "partials" / partial
                ).read_text(encoding="utf-8")
                self.assertIn("admin-toolbar-search", text)
                self.assertIn("data-filter-singular=", text)
                self.assertIn("data-filter-plural=", text)


if __name__ == "__main__":
    unittest.main()
