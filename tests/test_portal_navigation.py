import re
import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask, render_template, request, url_for

from app.extensions import csrf, limiter
from app.routes.dashboard_routes import DashboardRoutes


ROOT = Path(__file__).resolve().parents[1]

MENU = "partials/portal_menu.html"

# Every destination the portal offered before the shared menu was introduced,
# plus the prescription records page the menu now links to.
EXPECTED_DESTINATIONS = [
    ("dashboard.dashboard", "Dashboard"),
    ("calendar.index", "Calendar"),
    ("doctors.search", "Find a Doctor"),
    ("/find-care", "Find Care"),
    ("map.facility_map", "Facility Map"),
    ("prescription_records.dashboard", "Prescription Records"),
    ("prescriptions.checker", "Prescription Checker"),
    ("medicine_reminder.index", "Medicine Reminder"),
    ("health_history.index", "Health History"),
    ("vault.vault", "My Health"),
    ("emergency.emergency_qr", "Emergency QR"),
    ("emergency.emergency_support", "Emergency Support"),
    ("profile.profile", "Profile"),
    ("feedback.index", "Feedback"),
    ("pages.about", "About MediLink"),
    ("auth.logout", "Log out"),
]

# Every page that renders the shared portal shell.
PORTAL_TEMPLATES = (
    "dashboard.html",
    "calendar.html",
    "health-history.html",
    "medicine-reminder.html",
    "profilemanagement.html",
    "feedback.html",
    "prescription-records.html",
    "prescription-upload.html",
    "prescription-edit.html",
    "prescription-details.html",
    "emergency-support.html",
    "vault.html",
    "emergency-qr.html",
    "find_care.html",
    "hospitalprofile.html",
    "prescription-checker.html",
    "doctor-search.html",
    "doctor-profile.html",
    "map.html",
)

# The hamburger drawer this menu replaced.
RETIRED_CHROME = (
    "app/templates/partials/portal_sidebar.html",
    "app/templates/partials/portal_topbar.html",
    "app/templates/partials/portal_footer.html",
    "app/static/js/portal-nav.js",
)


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
        _stub_blueprint(
            "doctors",
            [
                ("/doctors", "search", "doctors"),
                ("/doctors/<int:doctor_id>", "doctor_detail", "doctor-detail"),
            ],
        )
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
        _stub_blueprint("profile", [("/profile", "profile", "profile")])
    )
    app.register_blueprint(
        _stub_blueprint("feedback", [("/feedback", "index", "feedback")])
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
            "medicine_reminder",
            [("/medicine-reminder", "index", "medicine-reminder")],
        )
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

    dashboard_routes = DashboardRoutes()
    dashboard_routes.register()
    app.register_blueprint(dashboard_routes.bp)

    @app.route("/menu")
    def menu_partial():
        return render_template(
            MENU,
            active_page=request.args.get("page", ""),
        )

    return app


class PortalNavigationTests(unittest.TestCase):
    def setUp(self):
        self.app = create_portal_nav_app()
        self.client = self.app.test_client()

    def menu_html(self, active_page=""):
        response = self.client.get("/menu", query_string={"page": active_page})
        self.assertEqual(response.status_code, 200)
        return response.get_data(as_text=True)

    def test_every_destination_is_preserved(self):
        html = self.menu_html()
        anchors = {
            href: re.sub(r"<[^>]+>", "", body).strip()
            for href, body in re.findall(
                r'<a\s[^>]*href="([^"]*)"[^>]*>(.*?)</a>', html, re.S
            )
        }

        with self.app.test_request_context():
            for endpoint, label in EXPECTED_DESTINATIONS:
                with self.subTest(destination=label):
                    href = endpoint if endpoint.startswith("/") else url_for(endpoint)
                    if endpoint == "auth.logout":
                        form = re.search(
                            r'<form[^>]*action="([^"]*)"[^>]*>(.*?)</form>', html, re.S
                        )
                        self.assertIsNotNone(form)
                        self.assertEqual(form.group(1), href)
                        self.assertIn(
                            label, re.sub(r"<[^>]+>", "", form.group(2)).strip()
                        )
                        self.assertIn('name="csrf_token"', form.group(0))
                        self.assertIn('method="post"', form.group(0))
                        continue
                    self.assertIn(href, anchors)
                    self.assertIn(label, anchors[href])

        self.assertEqual(html.count('class="menu-link'), len(EXPECTED_DESTINATIONS))

    def test_menu_labels_stay_readable_when_collapsed(self):
        html = self.menu_html()

        # The collapsed rail hides labels with opacity/width, never display:none,
        # so the links keep their accessible names.
        self.assertEqual(html.count('class="menu-label"'), len(EXPECTED_DESTINATIONS))
        self.assertIn("MENU", html)
        self.assertIn("ACCOUNT", html)

    def test_slider_handle_replaces_the_hamburger(self):
        html = self.menu_html()

        self.assertIn('id="portalMenu"', html)
        self.assertIn('class="portal-menu is-collapsed"', html)
        self.assertIn('id="portalMenuHandle"', html)
        self.assertIn('class="menu-handle"', html)
        self.assertIn('aria-controls="portalMenu"', html)
        self.assertIn('aria-expanded="false"', html)
        self.assertIn('aria-label="Expand navigation menu"', html)
        self.assertIn('data-lucide="chevrons-left-right"', html)
        self.assertNotIn("<span></span>", html)

    def test_active_page_is_marked_for_each_section(self):
        for active_page, label in (
            ("dashboard", "Dashboard"),
            ("calendar", "Calendar"),
            ("doctors", "Find a Doctor"),
            ("hospitals", "Find Care"),
            ("map", "Facility Map"),
            ("emergency_finder", "Find Care"),
            ("find_care", "Find Care"),
            ("prescriptions", "Prescription Records"),
            ("checker", "Prescription Checker"),
            ("medicine_reminder", "Medicine Reminder"),
            ("health_history", "Health History"),
            ("vault", "My Health"),
            ("emergency_qr", "Emergency QR"),
            ("emergency", "Emergency Support"),
            ("profile", "Profile"),
            ("feedback", "Feedback"),
            ("about", "About MediLink"),
        ):
            with self.subTest(active_page=active_page):
                html = self.menu_html(active_page)
                match = re.search(
                    r'<a href="[^"]*" class="menu-link[^"]*active[^"]*"[^>]*>'
                    r"(.*?)</a>",
                    html,
                    re.S,
                )
                self.assertIsNotNone(match)
                self.assertIn(label, match.group(1))
                self.assertIn('aria-current="page"', match.group(0))

    def test_active_page_falls_back_to_the_current_route(self):
        with self.app.test_request_context("/health-history"):
            html = render_template(MENU)

        match = re.search(
            r'<a href="[^"]*" class="menu-link[^"]*active[^"]*"[^>]*>(.*?)</a>',
            html,
            re.S,
        )
        self.assertIsNotNone(match)
        self.assertIn("Health History", match.group(1))
        self.assertIn('aria-current="page"', match.group(0))
        self.assertEqual(html.count('aria-current="page"'), 1)

    def test_active_page_falls_back_for_calendar_route(self):
        with self.app.test_request_context("/calendar"):
            html = render_template(MENU)

        match = re.search(
            r'<a href="[^"]*" class="menu-link[^"]*active[^"]*"[^>]*>(.*?)</a>',
            html,
            re.S,
        )
        self.assertIsNotNone(match)
        self.assertIn("Calendar", match.group(1))
        self.assertIn('aria-current="page"', match.group(0))
        self.assertEqual(html.count('aria-current="page"'), 1)

    def test_active_page_falls_back_for_doctor_detail_route(self):
        with self.app.test_request_context("/doctors/1"):
            html = render_template(MENU)

        match = re.search(
            r'<a href="[^"]*" class="menu-link[^"]*active[^"]*"[^>]*>(.*?)</a>',
            html,
            re.S,
        )
        self.assertIsNotNone(match)
        self.assertIn("Find a Doctor", match.group(1))
        self.assertIn('aria-current="page"', match.group(0))
        self.assertEqual(html.count('aria-current="page"'), 1)

    def test_active_page_falls_back_for_feedback_route(self):
        with self.app.test_request_context("/feedback"):
            html = render_template(MENU)

        match = re.search(
            r'<a href="[^"]*" class="menu-link[^"]*active[^"]*"[^>]*>(.*?)</a>',
            html,
            re.S,
        )
        self.assertIsNotNone(match)
        self.assertIn("Feedback", match.group(1))
        self.assertIn('aria-current="page"', match.group(0))
        self.assertEqual(html.count('aria-current="page"'), 1)

    def test_active_page_falls_back_for_emergency_finder_route(self):
        with self.app.test_request_context("/emergencyfinder"):
            html = render_template(MENU)

        match = re.search(
            r'<a href="[^"]*" class="menu-link[^"]*active[^"]*"[^>]*>(.*?)</a>',
            html,
            re.S,
        )
        self.assertIsNotNone(match)
        self.assertIn("Find Care", match.group(1))
        self.assertIn('aria-current="page"', match.group(0))
        self.assertEqual(html.count('aria-current="page"'), 1)

    def test_hospital_profile_route_has_no_dedicated_menu_item(self):
        with self.app.test_request_context("/hospitalprofile/4"):
            html = render_template(MENU)

        self.assertNotIn("Hospital Profile", html)
        self.assertNotIn('class="menu-link active"', html)
        self.assertEqual(html.count('aria-current="page"'), 0)

    def test_active_page_falls_back_for_emergency_qr_and_hospital_directory(self):
        for path, label in (
            ("/emergency-qr", "Emergency QR"),
            ("/hospitalsearch", "Find Care"),
        ):
            with self.subTest(path=path):
                with self.app.test_request_context(path):
                    html = render_template(MENU)

                match = re.search(
                    r'<a href="[^"]*" class="menu-link[^"]*active[^"]*"[^>]*>(.*?)</a>',
                    html,
                    re.S,
                )
                self.assertIsNotNone(match)
                self.assertIn(label, match.group(1))
                self.assertIn('aria-current="page"', match.group(0))
                self.assertEqual(html.count('aria-current="page"'), 1)

    def test_inactive_pages_are_not_marked(self):
        html = self.menu_html("dashboard")

        self.assertEqual(html.count('aria-current="page"'), 1)

    def test_dashboard_renders_the_shared_menu_and_script(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

        with patch(
            "app.controllers.dashboard_controller.VaultModel.records_for_user",
            return_value=[],
        ), patch(
            "app.controllers.dashboard_controller.PrescriptionModel.active_for_user",
            return_value=[],
        ), patch(
            "app.controllers.dashboard_controller.DoctorModel.appointments_for",
            return_value=[],
        ):
            response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("js/portal-menu.js", html)
        self.assertIn('id="portalMenu"', html)
        self.assertIn('id="portalMenuHandle"', html)
        self.assertIn('class="top-header"', html)
        self.assertIn('class="page-footer"', html)

    def test_map_page_renders_the_shared_layout_and_keeps_map_view_id(self):
        with self.app.test_request_context("/map"):
            html = render_template("map.html")

        self.assertIn('class="portal-shell"', html)
        self.assertIn('id="portalMenu"', html)
        self.assertRegex(html, r'<main class="page-shell[^"]*" id="map-view">')
        self.assertIn('id="facilityMap"', html)
        self.assertIn("js/map.js", html)
        self.assertIn(
            'href="/map" class="menu-link active" aria-current="page"', html
        )

    def test_every_portal_page_uses_the_one_shared_shell(self):
        layout = (ROOT / "app" / "templates" / "portal_base.html").read_text(
            encoding="utf-8"
        )
        self.assertIn('partials/portal_menu.html', layout)
        self.assertIn("js/portal-menu.js", layout)
        self.assertIn('partials/site_header.html', layout)
        self.assertIn('partials/site_footer.html', layout)
        self.assertIn('class="portal-shell"', layout)
        self.assertIn('class="portal-body"', layout)

        for template in PORTAL_TEMPLATES:
            with self.subTest(template=template):
                source = (ROOT / "app" / "templates" / template).read_text(
                    encoding="utf-8"
                )
                self.assertIn("{% extends \"portal_base.html\" %}", source)
                self.assertNotIn("partials/portal_menu.html", source)
                self.assertNotIn("js/portal-menu.js", source)
                self.assertNotIn("portal-shell", source)
                self.assertNotIn("portal-body", source)
                self.assertNotIn("portal_sidebar", source)
                self.assertNotIn("portal_topbar", source)
                self.assertNotIn("portal_footer", source)
                # Pages inherit the layout's header and footer.
                self.assertNotIn("{% block header %}", source)
                self.assertNotIn("{% block footer %}", source)

    def test_retired_hamburger_chrome_is_gone(self):
        for relative in RETIRED_CHROME:
            with self.subTest(path=relative):
                self.assertFalse((ROOT / relative).exists(), relative)

    def test_map_page_uses_facility_map_label(self):
        html = (ROOT / "app" / "templates" / "map.html").read_text(encoding="utf-8")
        self.assertIn("Facility Map — MediLink", html)
        self.assertIn('aria-label="Facility Map and Facility Details"', html)
        self.assertNotIn("Interactive Map", html)

        header = (
            ROOT / "app" / "templates" / "partials" / "site_header.html"
        ).read_text(encoding="utf-8")
        self.assertIn(">Facility Map</a>", header)
        self.assertNotIn("Interactive Map", header)

        menu = (
            ROOT / "app" / "templates" / "partials" / "portal_menu.html"
        ).read_text(encoding="utf-8")
        self.assertIn('title="Facility Map"', menu)
        self.assertIn(">Facility Map</span>", menu)
        self.assertNotIn("Interactive Map", menu)


class NavigationAssetTests(unittest.TestCase):
    """The suite has no browser, so the required behaviours are asserted
    against the shipped assets."""

    def setUp(self):
        self.script = (ROOT / "app" / "static" / "js" / "portal-menu.js").read_text(
            encoding="utf-8"
        )
        self.styles = (ROOT / "app" / "static" / "css" / "portal.css").read_text(
            encoding="utf-8"
        )

    def test_script_only_toggles_the_existing_menu(self):
        self.assertIn('getElementById("portalMenu")', self.script)
        self.assertIn('getElementById("portalMenuHandle")', self.script)
        self.assertNotIn("createElement", self.script)

    def test_script_remembers_the_choice_between_pages(self):
        self.assertIn("localStorage.getItem", self.script)
        self.assertIn("localStorage.setItem", self.script)

    def test_script_updates_the_handle_for_assistive_technology(self):
        self.assertIn('classList.toggle("is-collapsed"', self.script)
        self.assertIn('setAttribute("aria-expanded"', self.script)
        self.assertIn('"aria-label"', self.script)
        self.assertIn("Collapse navigation menu", self.script)
        self.assertIn("Expand navigation menu", self.script)

    def test_script_starts_collapsed_on_narrow_screens(self):
        self.assertIn("(max-width: 820px)", self.script)
        self.assertIn("narrow.matches", self.script)

    def test_script_defaults_to_the_collapsed_rail(self):
        self.assertIn("setOpen(stored === true)", self.script)

    def test_script_closes_the_mobile_drawer_and_traps_hidden_links(self):
        self.assertIn("section.inert = hidden", self.script)
        self.assertIn('event.key !== "Escape"', self.script)
        self.assertIn("menu.contains(event.target)", self.script)
        self.assertIn('narrow.addEventListener("change"', self.script)

    def test_narrow_screens_turn_the_menu_into_an_overlay_drawer(self):
        self.assertIn("@media (max-width: 820px)", self.styles)
        narrow = self.styles.split("@media (max-width: 820px)", 1)[1].split(
            "@media (max-width: 560px)", 1
        )[0]
        self.assertIn("position: fixed", narrow)
        self.assertIn("transform: translateX(-100%)", narrow)
        self.assertIn("right: -17px", narrow)
        self.assertIn(".portal-menu.is-collapsed .menu-handle", narrow)
        self.assertIn("right: -35px", narrow)
        self.assertIn("z-index: 90", narrow)
        self.assertIn("--menu-open-w: min(248px, 82vw)", narrow)

    def test_stylesheet_animates_desktop_width_smoothly(self):
        self.assertIn(
            "transition: width var(--motion-menu) var(--ease-smooth)",
            self.styles,
        )
        self.assertIn("transition: transform var(--motion-menu)", self.styles)
        self.assertIn(".portal-menu.is-collapsed", self.styles)
        self.assertIn("--menu-open-w: 248px", self.styles)
        self.assertIn("--menu-closed-w: 64px", self.styles)

    def test_stylesheet_animates_menu_labels_and_icons(self):
        self.assertIn(
            "max-width var(--motion-menu) var(--ease-smooth)", self.styles
        )
        self.assertIn("gap var(--motion-menu) var(--ease-smooth)", self.styles)
        self.assertIn("padding var(--motion-menu) var(--ease-smooth)", self.styles)

    def test_handle_is_a_round_button_that_toggles_the_menu(self):
        self.assertIn(".menu-handle", self.styles)
        self.assertIn("right: -18px", self.styles)
        self.assertIn("width: 36px", self.styles)
        self.assertIn("height: 36px", self.styles)
        self.assertIn("border-radius: 50%", self.styles)
        self.assertIn(".portal-menu.is-collapsed .handle-icon", self.styles)
        self.assertIn("rotate(180deg)", self.styles)

    def test_stylesheet_honours_reduced_motion(self):
        self.assertIn("@media (prefers-reduced-motion: reduce)", self.styles)
        reduced = self.styles.split("prefers-reduced-motion: reduce", 1)[1]

        for selector in (".portal-menu", ".menu-link", ".handle-icon"):
            with self.subTest(selector=selector):
                self.assertIn(selector, reduced)

        self.assertIn("transition-duration: 0.01ms !important", reduced)


class PageTransitionAssetTests(unittest.TestCase):
    def setUp(self):
        self.styles = (ROOT / "app" / "static" / "css" / "base.css").read_text(
            encoding="utf-8"
        )

    def test_pages_use_slow_smooth_transitions_between_navigations(self):
        self.assertIn("@view-transition", self.styles)
        self.assertIn("navigation: auto", self.styles)
        self.assertIn("::view-transition-old(root)", self.styles)
        self.assertIn("::view-transition-new(root)", self.styles)
        self.assertIn("--motion-page: 460ms", self.styles)
        self.assertIn("--ease-smooth: cubic-bezier(0.65, 0, 0.35, 1)", self.styles)
        self.assertIn(
            "animation: page-fade-in var(--motion-page) var(--ease-smooth) both",
            self.styles,
        )

    def test_page_transitions_are_disabled_for_reduced_motion(self):
        reduced = self.styles.split("prefers-reduced-motion: reduce", 1)[1]
        self.assertIn("::view-transition-old(*)", reduced)
        self.assertIn("::view-transition-new(*)", reduced)
        self.assertIn("animation: none !important", reduced)
        self.assertIn(".page-shell", reduced)


if __name__ == "__main__":
    unittest.main()
