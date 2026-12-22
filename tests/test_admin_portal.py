import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from app.extensions import csrf, limiter
from app.routes import AdminRoutes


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

    @patch("app.controllers.admin_controller.FacilityModel")
    @patch("app.controllers.admin_controller.DoctorModel")
    def test_admin_hospitals_page_renders_live_facilities_and_doctors(
        self, doctor_model_class, facility_model_class
    ):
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

        response = self.client.get("/admin/hospitals")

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

    @patch("app.controllers.admin_controller.FacilityModel")
    @patch("app.controllers.admin_controller.EmergencyContactModel")
    def test_admin_emergency_page_renders_live_contacts_and_counts(
        self, contact_model_class, facility_model_class
    ):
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

    @patch("app.controllers.admin_controller.FacilityModel")
    @patch("app.controllers.admin_controller.EmergencyContactModel")
    @patch("app.controllers.admin_controller.DoctorModel")
    @patch("app.controllers.admin_controller.UserModel")
    def test_admin_pages_share_chrome_navigation_and_active_state(
        self,
        user_model_class,
        doctor_model_class,
        contact_model_class,
        facility_model_class,
    ):
        user_model_class.return_value.count_all.return_value = 1
        user_model_class.return_value.find_all.return_value = []
        doctor_model_class.return_value.count_all.return_value = 0
        doctor_model_class.return_value.search.return_value = []
        contact_model_class.return_value.count_all.return_value = 0
        contact_model_class.return_value.find_all.return_value = []
        facility_model_class.return_value.find_all_facilities.return_value = []
        self._login_as_admin("Safal Giri")

        active_labels = {
            "/admin": "Overview",
            "/admin/hospitals": "Hospitals &amp; Doctors",
            "/admin/users": "Users &amp; Records",
            "/admin/emergency": "Emergency &amp; QR",
        }
        for path, active_label in active_labels.items():
            with self.subTest(path=path):
                response = self.client.get(path)

                self.assertEqual(response.status_code, 200)
                html = response.data.decode()
                self.assertIn(
                    '<a href="/admin" class="header-brand" aria-label="Back to admin overview">',
                    html,
                )
                self.assertNotIn('aria-label="Back to MediLink home"', html)
                self.assertIn('<div class="admin-icon" aria-hidden="true">SG</div>', html)
                self.assertIn("<span>Safal Giri</span>", html)
                self.assertIn(
                    f'class="nav-link active">{active_label}</a>', html
                )
                self.assertEqual(html.count('aria-current="page"'), 1)
                for link in (
                    "/admin",
                    "/admin/hospitals",
                    "/admin/users",
                    "/admin/emergency",
                ):
                    self.assertIn(f'href="{link}"', html)
                self.assertIn('class="page-footer"', html)
                self.assertIn("&copy; 2026 MediLink. All rights reserved.", html)
                self.assertIn("css/ap_style.css", html)
                self.assertIn("css/admin-portal.css", html)
                self.assertNotIn('id="medibot"', html)
                self.assertNotIn("css/medibot.css", html)
                self.assertNotIn("js/medibot.js", html)
                if path == "/admin":
                    self.assertIn("js/style.js", html)
                    self.assertNotIn("js/admin-portal.js", html)
                else:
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

    def test_admin_overview_requires_admin_role(self):
        response = self.client.get("/admin")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

        with self.client.session_transaction() as session:
            session["user_id"] = 2
            session["role"] = "user"

        response = self.client.get("/admin")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/dashboard", response.headers["Location"])

    @patch("app.controllers.admin_controller.FacilityModel")
    @patch("app.controllers.admin_controller.EmergencyContactModel")
    @patch("app.controllers.admin_controller.DoctorModel")
    @patch("app.controllers.admin_controller.UserModel")
    def test_admin_portal_renders_real_stats_and_registrations(
        self,
        user_model_class,
        doctor_model_class,
        contact_model_class,
        facility_model_class,
    ):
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

        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["role"] = "admin"

        response = self.client.get("/admin")

        self.assertEqual(response.status_code, 200)
        html = response.data.decode()
        self.assertRegex(html, r"Total Users</p>\s*<h2>3</h2>")
        self.assertRegex(html, r"Hospitals</p>\s*<h2>2</h2>")
        self.assertRegex(html, r"Doctors</p>\s*<h2>7</h2>")
        self.assertIn("Asha Rai", html)
        self.assertIn('status-badge status-admin', html)
        self.assertNotIn('<span class="active">', html)
        self.assertIn("Monthly activity tracking is not available yet.", html)
        self.assertIn('class="overview-bars"', html)
        self.assertIn("<progress", html)
        self.assertNotIn("2,480", html)
        self.assertNotIn("Aarav Sharma", html)


class AdminPortalTemplateHygieneTests(unittest.TestCase):
    TEMPLATE_DIR = ROOT / "app" / "templates"
    NEW_TEMPLATES = (
        "admin-users.html",
        "admin-hospitals.html",
        "admin-emergency.html",
    )

    def test_normal_site_chrome_does_not_link_to_admin_portal(self):
        for relative in (
            "homepage.html",
            "dashboard.html",
            "partials/site_header.html",
            "partials/portal_menu.html",
            "partials/site_footer.html",
        ):
            with self.subTest(template=relative):
                text = (self.TEMPLATE_DIR / relative).read_text(encoding="utf-8")
                self.assertNotIn("url_for('admin.", text)
                self.assertNotIn('href="/admin', text)

    def test_new_templates_use_base_layout_and_shared_assets(self):
        for template_name in self.NEW_TEMPLATES:
            with self.subTest(template=template_name):
                text = (self.TEMPLATE_DIR / template_name).read_text(
                    encoding="utf-8"
                )

                self.assertTrue(text.startswith('{% extends "base.html" %}'))
                self.assertIn('{% include "partials/admin_nav.html" %}', text)
                self.assertIn("css/ap_style.css", text)
                self.assertIn("css/admin-portal.css", text)
                self.assertIn("js/admin-portal.js", text)
                self.assertIn("admin-toolbar-search", text)
                self.assertIn("data-filter-singular=", text)
                self.assertIn("data-filter-plural=", text)
                self.assertIn('class="header-brand"', text)
                self.assertIn("{% block header %}{% endblock %}", text)
                self.assertNotIn("{% block footer %}{% endblock %}", text)
                self.assertNotIn("js/style.js", text)
                self.assertNotIn("href=\"#\"", text)
                for old_link in (
                    'href="overview.html"',
                    'href="users.html"',
                    'href="hospital.html"',
                    'href="emergency.html"',
                    'href="medibot.html"',
                ):
                    self.assertNotIn(old_link, text)
                for retired in (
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
                ):
                    self.assertNotIn(retired, text)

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
        overview = (self.TEMPLATE_DIR / "adminmanagement.html").read_text(
            encoding="utf-8"
        )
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
            r"\.nav-links \.nav-link\s*\{[^}]*display:\s*inline-flex;[^}]*min-height:\s*38px;",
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

    def test_shared_admin_assets_contain_no_prototype_handlers(self):
        css = (ROOT / "app" / "static" / "css" / "admin-portal.css").read_text(
            encoding="utf-8"
        )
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
            ".nav-links",
            ".admin-table",
            ".filter-pill",
            ".status-badge",
            ".admin-search",
            ".admin-toolbar-search",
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

        self.assertRegex(ap_style, r"\.dashboard\s*\{[^}]*width:\s*100%;")
        self.assertIn("data-filter-input", js)
        self.assertIn("data-category-filter", js)
        self.assertIn("dataset.filterSingular", js)
        self.assertIn("dataset.filterPlural", js)
        self.assertNotIn("showToast", js)
        self.assertNotIn("openModal", js)
        self.assertNotIn("swapLogo", js)

        for endpoint in (
            "admin.admin",
            "admin.hospitals",
            "admin.users",
            "admin.emergency",
        ):
            self.assertIn(f"url_for('{endpoint}')", nav)
        self.assertNotIn("medibot", nav)


if __name__ == "__main__":
    unittest.main()
