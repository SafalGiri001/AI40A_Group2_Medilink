import re
import unittest
from pathlib import Path

from flask import Blueprint, Flask, render_template, request, url_for

from app.extensions import csrf, limiter
from app.routes.dashboard_routes import DashboardRoutes


ROOT = Path(__file__).resolve().parents[1]

SIDEBAR = "partials/portal_sidebar.html"
TOPBAR = "partials/portal_topbar.html"

# Every destination the portal sidebar offered before the hamburger was added.
EXPECTED_DESTINATIONS = [
    ("dashboard.dashboard", "Dashboard"),
    ("doctors.search", "Find a Doctor"),
    ("map.facility_map", "Interactive Map"),
    ("prescription_records.dashboard", "Prescription Records"),
    ("prescriptions.checker", "Prescription Checker"),
    ("emergency.emergency_support", "Emergency Support"),
    ("profile.profile", "Profile Settings"),
    ("pages.about", "About MediLink"),
    ("auth.logout", "Log out"),
]


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)

    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)

    return bp


def create_portal_nav_app():
    app = Flask(
        "medilink-portal-nav-tests",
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
        _stub_blueprint("auth", [("/logout", "logout", "logout")])
    )
    app.register_blueprint(
        _stub_blueprint("doctors", [("/doctors", "search", "doctors")])
    )
    app.register_blueprint(
        _stub_blueprint("map", [("/map", "facility_map", "map")])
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
        _stub_blueprint(
            "emergency",
            [("/emergency-support", "emergency_support", "emergency-support")],
        )
    )

    dashboard_routes = DashboardRoutes()
    dashboard_routes.register()
    app.register_blueprint(dashboard_routes.bp)

    @app.route("/nav")
    def nav_partial():
        return render_template(
            SIDEBAR,
            active_page=request.args.get("page", ""),
            user_name="Asha Rai",
            initials="AR",
        )

    @app.route("/topbar")
    def topbar_partial():
        return render_template(TOPBAR, user_name="Asha Rai", initials="AR")

    return app


class PortalNavigationTests(unittest.TestCase):
    def setUp(self):
        self.app = create_portal_nav_app()
        self.client = self.app.test_client()

    def sidebar_html(self, active_page=""):
        response = self.client.get("/nav", query_string={"page": active_page})
        self.assertEqual(response.status_code, 200)
        return response.get_data(as_text=True)

    def test_hamburger_is_labelled_and_wired_to_the_sidebar(self):
        html = self.client.get("/topbar").get_data(as_text=True)

        self.assertIn('id="portalMenuButton"', html)
        self.assertIn('aria-controls="portalSidebar"', html)
        self.assertIn('aria-expanded="false"', html)
        self.assertIn('aria-label="Open navigation menu"', html)
        self.assertEqual(html.count("<span></span>"), 3)

        self.assertIn('id="portalSidebar"', self.sidebar_html())

    def test_every_existing_destination_is_preserved(self):
        html = self.sidebar_html()
        anchors = {
            href: re.sub(r"<[^>]+>", "", body).strip()
            for href, body in re.findall(
                r'<a\s[^>]*href="([^"]*)"[^>]*>(.*?)</a>', html, re.S
            )
        }

        with self.app.test_request_context():
            for endpoint, label in EXPECTED_DESTINATIONS:
                with self.subTest(destination=label):
                    href = url_for(endpoint)
                    self.assertIn(href, anchors)
                    self.assertIn(label, anchors[href])

        self.assertEqual(html.count('class="sidebar-link'), len(EXPECTED_DESTINATIONS))

    def test_brand_and_logout_stay_reachable(self):
        html = self.sidebar_html()

        self.assertIn("MediLink", html)
        self.assertIn('class="brand-logo"', html)
        self.assertIn("Log out", html)

    def test_nav_labels_survive_the_collapsed_rail(self):
        html = self.sidebar_html()

        # The rail hides labels with opacity/width, never display:none, so the
        # links keep their accessible names when collapsed.
        self.assertEqual(html.count('class="sidebar-label"'), len(EXPECTED_DESTINATIONS))

    def test_nav_entries_carry_a_stagger_order(self):
        html = self.sidebar_html()

        for index in range(len(EXPECTED_DESTINATIONS)):
            with self.subTest(index=index):
                self.assertIn(f'style="--i: {index}"', html)

    def test_drawer_overlay_and_group_separator_exist(self):
        html = self.sidebar_html()

        self.assertIn('id="portalOverlay"', html)
        self.assertIn('class="nav-divider"', html)
        self.assertIn("MENU", html)
        self.assertIn("ACCOUNT", html)

    def test_active_page_is_marked_for_each_section(self):
        for active_page, label in (
            ("dashboard", "Dashboard"),
            ("doctors", "Find a Doctor"),
            ("map", "Interactive Map"),
            ("prescriptions", "Prescription Records"),
            ("checker", "Prescription Checker"),
            ("emergency", "Emergency Support"),
            ("profile", "Profile Settings"),
        ):
            with self.subTest(active_page=active_page):
                html = self.sidebar_html(active_page)
                match = re.search(
                    r'<a href="[^"]*" class="sidebar-link[^"]*active[^"]*"[^>]*>'
                    r"(.*?)</a>",
                    html,
                    re.S,
                )
                self.assertIsNotNone(match)
                self.assertIn(label, match.group(1))
                self.assertIn('aria-current="page"', match.group(0))

    def test_inactive_pages_are_not_marked(self):
        html = self.sidebar_html("dashboard")

        self.assertEqual(html.count('aria-current="page"'), 1)

    def test_dashboard_loads_the_navigation_script(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("js/portal-nav.js", html)
        self.assertIn('id="portalMenuButton"', html)


class NavigationAssetTests(unittest.TestCase):
    """The suite has no browser, so the required behaviours are asserted
    against the shipped assets."""

    def setUp(self):
        self.script = (ROOT / "app" / "static" / "js" / "portal-nav.js").read_text(
            encoding="utf-8"
        )
        self.styles = (ROOT / "app" / "static" / "css" / "dashboard.css").read_text(
            encoding="utf-8"
        )

    def test_script_covers_every_dismiss_path(self):
        self.assertIn("Escape", self.script)
        self.assertIn('overlay.addEventListener("click"', self.script)
        self.assertIn('sidebar.addEventListener("click"', self.script)
        self.assertIn("nav-locked", self.script)
        self.assertIn("inert", self.script)
        self.assertIn("aria-expanded", self.script)
        self.assertIn("aria-label", self.script)
        self.assertIn("focus()", self.script)

    def test_script_only_toggles_the_existing_panel(self):
        self.assertIn('getElementById("portalMenuButton")', self.script)
        self.assertIn('getElementById("portalSidebar")', self.script)
        self.assertIn('getElementById("portalOverlay")', self.script)
        self.assertNotIn("createElement", self.script)

    def test_stylesheet_keeps_the_drawer_off_canvas_when_closed(self):
        self.assertIn("translateX(-100%)", self.styles)
        self.assertIn("visibility: hidden", self.styles)
        self.assertIn(".sidebar.is-open", self.styles)

    def test_stylesheet_defines_the_rail_and_the_breakpoint(self):
        self.assertIn(".sidebar.is-collapsed", self.styles)
        self.assertIn("@media (min-width: 821px)", self.styles)
        self.assertIn("@media (max-width: 820px)", self.styles)

    def test_stylesheet_honours_reduced_motion(self):
        self.assertIn("@media (prefers-reduced-motion: reduce)", self.styles)
        reduced = self.styles.split("prefers-reduced-motion: reduce", 1)[1]
        self.assertIn("transition-duration: 0.01ms !important", reduced)
        self.assertIn("transition-delay: 0s !important", reduced)


if __name__ == "__main__":
    unittest.main()
