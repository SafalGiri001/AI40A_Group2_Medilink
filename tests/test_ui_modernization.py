import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint


ROOT = Path(__file__).resolve().parents[1]


def read(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


class SharedNavigationPolishTests(unittest.TestCase):
    def test_base_layout_has_skip_link_main_landmark_and_back_to_top(self):
        base = read("app/templates/base.html")
        self.assertIn('<a class="skip-link" href="#main-content">Skip to main content</a>', base)
        self.assertIn('id="main-content"', base)
        self.assertIn('class="main-content" tabindex="-1"', base)
        self.assertIn('id="backToTop"', base)
        self.assertIn('aria-label="Back to top"', base)

    def test_header_and_footer_mark_current_page(self):
        header = read("app/templates/partials/site_header.html")
        self.assertIn('aria-current="page"', header)
        self.assertNotIn("data-command-open", header)
        footer = read("app/templates/partials/site_footer.html")
        self.assertIn('aria-current="page"', footer)

    def test_base_js_supports_scroll_chrome_and_skip_reduced_motion(self):
        base_js = read("app/static/js/base.js")
        self.assertIn("is-scrolled", base_js)
        self.assertIn("window.scrollY < 420", base_js)
        self.assertIn("prefersReducedMotion() ? \"auto\" : \"smooth\"", base_js)
        self.assertIn("--site-header-h", base_js)

    def test_base_css_has_skip_link_back_to_top_and_reduced_motion(self):
        base_css = read("app/static/css/base.css")
        for token in (
            ".skip-link",
            ".back-to-top",
            ".top-header.is-scrolled",
            ".nav-link[aria-current=\"page\"]",
            "prefers-reduced-motion",
        ):
            self.assertIn(token, base_css)


class ToastFeedbackTests(unittest.TestCase):
    def test_toast_region_and_api_exist(self):
        base = read("app/templates/base.html")
        self.assertIn('id="toastRegion"', base)
        self.assertIn('aria-live="polite"', base)
        base_js = read("app/static/js/base.js")
        self.assertIn("toast(message, options = {})", base_js)
        self.assertIn("is-leaving", base_js)
        self.assertIn("options.onDismiss", base_js)

    def test_toast_styles_and_saved_doctor_feedback(self):
        base_css = read("app/static/css/base.css")
        for token in (
            ".toast-region",
            ".toast-success",
            ".toast-progress",
            ".toast.is-paused",
            "@keyframes toast-in",
            "@keyframes toast-out",
        ):
            self.assertIn(token, base_css)
        doctor_search = read("app/static/js/doctor-search.js")
        self.assertIn("saved to your doctors", doctor_search)
        self.assertIn("removed from saved doctors", doctor_search)
        self.assertIn("ui.toast(", doctor_search)


class LiveIndicatorTests(unittest.TestCase):
    def test_map_page_has_live_status_summary_and_card_badges(self):
        template = read("app/templates/map.html")
        for token in (
            'id="mapLiveStatus"',
            'id="mapLiveSummary"',
            'id="mapLiveUpdated"',
            "live-pulse",
        ):
            self.assertIn(token, template)
        script = read("app/static/js/map.js")
        for token in (
            "function updateLiveStatus(filtered)",
            "facility.openNow === true",
            "shown open now",
            "Open now",
            "Closed now",
            "Checked at ${nepalTimeLabel()} NPT",
            "Asia/Kathmandu",
            "detail-live-status",
            "facility-status",
        ):
            self.assertIn(token, script)
        styles = read("app/static/css/map.css")
        for token in (
            ".live-status-bar",
            ".detail-live-status",
            ".facility-status",
            "prefers-reduced-motion",
        ):
            self.assertIn(token, styles)

    def test_base_has_shared_live_dot_and_reduced_motion(self):
        base_css = read("app/static/css/base.css")
        for token in (
            ".live-dot.is-open",
            ".live-dot.is-closed",
            ".live-pulse::before",
            "@keyframes live-pulse-ring",
        ):
            self.assertIn(token, base_css)
        reduced = base_css[base_css.rfind("@media (prefers-reduced-motion: reduce)"):]
        self.assertIn(".live-pulse::before", reduced)

    def test_emergency_pages_render_live_status_regions(self):
        for template_path in (
            "app/templates/emergency-contact.html",
            "app/templates/emergency-support.html",
        ):
            template = read(template_path)
            for token in (
                'id="emergencyLive"',
                'id="emergencyLiveSummary"',
                'id="emergencyLiveTime"',
                "Live emergency status",
            ):
                self.assertIn(token, template)
        script = read("app/static/js/emergency-contact.js")
        for token in (
            "function isTraumaOpen(item)",
            "function updateLiveStatus()",
            "open now",
            "Open now",
            "Closed now",
            "Asia/Kathmandu",
            "ec-live",
        ):
            self.assertIn(token, script)
        styles = read("app/static/css/emergency-contact.css")
        for token in (
            ".emergency-live",
            ".ec-live.is-open",
            ".ec-live.is-closed",
            "prefers-reduced-motion",
        ):
            self.assertIn(token, styles)

    def test_emergency_finder_uses_real_open_status(self):
        template = read("app/templates/emergencyfinder.html")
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
        controller = read("app/controllers/emergency_controller.py")
        for token in (
            "from app.utils.opening_hours import NEPAL_TZ, is_open_now",
            'bool(hospital.get("emergency_24_7"))',
            'is_open_now(hospital.get("hours_badge") or "")',
            "open_count=sum(",
        ):
            self.assertIn(token, controller)
        styles = read("app/static/css/emergency-finder.css")
        for token in (".finder-live", ".badge-closed", "finder-live-in"):
            self.assertIn(token, styles)

    def test_emergency_contacts_api_marks_trauma_open_status(self):
        try:
            from tests.test_emergency_contacts import create_emergency_test_app
        except ImportError:
            from test_emergency_contacts import create_emergency_test_app

        app = create_emergency_test_app()
        client = app.test_client()
        with patch(
            "app.controllers.emergency_controller.EmergencyContactModel"
        ) as contact_model, patch(
            "app.controllers.emergency_controller.FacilityModel"
        ) as facility_model:
            contact_model.grouped.return_value = [
                {
                    "category": "Ambulance Services",
                    "items": [{"title": "Ambulance", "phone": "102"}],
                }
            ]
            facility_model.return_value.find_all_facilities.return_value = [
                {
                    "type": "trauma",
                    "name": "Open Trauma Center",
                    "hours": "Open 24 hours",
                    "emergency247": True,
                },
                {
                    "type": "trauma",
                    "name": "Closed Trauma Center",
                    "hours": "Sun 9:00 AM - 5:00 PM",
                    "emergency247": False,
                    "openNow": False,
                },
            ]
            response = client.get("/api/emergency-contacts")

        self.assertEqual(response.status_code, 200)
        trauma_group = next(
            group
            for group in response.get_json()
            if group["kind"] == "trauma"
        )
        items = {item["title"]: item for item in trauma_group["items"]}
        self.assertTrue(items["Open Trauma Center"]["openNow"])
        self.assertFalse(items["Closed Trauma Center"]["openNow"])

    @patch("app.controllers.emergency_controller.FacilityModel.get_all")
    def test_emergency_finder_renders_live_availability(self, get_all):
        try:
            from tests.test_emergency_contacts import create_emergency_test_app
        except ImportError:
            from test_emergency_contacts import create_emergency_test_app

        get_all.return_value = [
            {
                "hospital_id": 11,
                "num": 1,
                "radio_id": "facility-11",
                "detail_id": "detail-11",
                "name": "Norvic Hospital",
                "facility_type": "Hospital",
                "address": "Thapathali, Kathmandu",
                "tags": "Emergency",
                "entrance": "Main gate",
                "hours_badge": "Open 24 hours",
                "services": ["Emergency care"],
                "distance_km": 1.2,
                "drive_mins": 4,
            },
            {
                "hospital_id": 12,
                "num": 2,
                "radio_id": "facility-12",
                "detail_id": "detail-12",
                "name": "Evening Clinic",
                "facility_type": "Hospital",
                "address": "Lagankhel, Lalitpur",
                "tags": "Emergency",
                "entrance": "Side gate",
                "hours_badge": "",
                "services": ["Emergency care"],
                "distance_km": 3.4,
                "drive_mins": 10,
            },
        ]
        app = create_emergency_test_app()
        hospital_bp = Blueprint("hospital", __name__)
        hospital_bp.add_url_rule(
            "/hospital/<int:hospital_id>",
            "profile_by_id",
            lambda hospital_id: f"hospital-{hospital_id}",
        )
        app.register_blueprint(hospital_bp)
        client = app.test_client()

        response = client.get("/emergencyfinder")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("1 of 2 facilities open now", html)
        self.assertIn("Open now", html)
        self.assertIn("Closed now", html)
        self.assertRegex(html, r"Checked at \d{1,2}:\d{2} [AP]M NPT")


class ThemeToggleTests(unittest.TestCase):
    def test_base_layout_applies_saved_theme_before_paint_and_loads_theme_css(self):
        base = read("app/templates/base.html")
        self.assertIn('<html lang="en" data-theme="light">', base)
        self.assertIn('localStorage.getItem("medilink.theme")', base)
        self.assertIn("document.documentElement.dataset.theme = theme", base)
        self.assertIn("css/theme.css", base)
        self.assertLess(base.index("{% block styles %}"), base.index("css/theme.css"))

    def test_theme_toggle_markup_and_placement(self):
        partial = read("app/templates/partials/theme_toggle.html")
        for token in (
            "data-theme-toggle",
            'aria-pressed="false"',
            "Switch to dark theme",
            "theme-icon-moon",
            "theme-icon-sun",
            'data-lucide="moon"',
            'data-lucide="sun"',
        ):
            self.assertIn(token, partial)

        header = read("app/templates/partials/site_header.html")
        self.assertIn('partials/theme_toggle.html', header)
        self.assertIn("header-actions", header)
        self.assertGreater(
            header.index("partials/theme_toggle.html"),
            header.index("user-chip"),
        )
        self.assertIn(
            "partials/theme_toggle.html",
            read("app/templates/partials/auth_header.html"),
        )
        for admin in (
            "adminmanagement",
            "admin-users",
            "admin-emergency",
            "admin-hospitals",
        ):
            with self.subTest(admin=admin):
                self.assertIn(
                    "partials/theme_toggle.html",
                    read(f"app/templates/{admin}.html"),
                )

    def test_base_js_persists_and_syncs_theme_controls(self):
        base_js = read("app/static/js/base.js")
        for token in (
            'THEME_KEY = "medilink.theme"',
            'querySelectorAll("[data-theme-toggle]")',
            'setAttribute("aria-pressed"',
            'setAttribute("content", dark ? "#0b0c0e" : "#2563eb")',
            "localStorage.setItem(THEME_KEY, next)",
            'addEventListener("storage"',
        ):
            self.assertIn(token, base_js)

    def test_theme_css_defines_gray_black_dark_palette_and_toggle(self):
        styles = read("app/static/css/theme.css")
        for token in (
            'html[data-theme="dark"]',
            "--bg-page: #0b0c0e",
            "--bg-surface: #15171a",
            "--text-primary: #f2f4f7",
            ".theme-toggle",
            ".theme-icon-sun",
            "@media (prefers-reduced-motion: reduce)",
        ):
            self.assertIn(token, styles)
        self.assertNotIn("#08111f", styles)

    def test_ambient_background_is_pinned_to_viewport_for_all_pages(self):
        base_css = read("app/static/css/base.css")
        body_rule = base_css.split("body {", 1)[1].split("}", 1)[0]
        self.assertIn("radial-gradient(", body_rule)
        self.assertIn("background-attachment: fixed;", body_rule)


class PageMotionAndAccessibilityTests(unittest.TestCase):
    def test_every_animated_stylesheet_honors_reduced_motion(self):
        for path in sorted((ROOT / "app/static/css").glob("*.css")):
            styles = path.read_text(encoding="utf-8")
            if "transition:" in styles or "animation:" in styles:
                self.assertIn(
                    "prefers-reduced-motion",
                    styles,
                    f"{path.name} animates without a reduced-motion rule",
                )

    def test_page_specific_motion_is_wired_to_templates(self):
        finder_template = read("app/templates/emergencyfinder.html")
        self.assertIn('style="--facility-index: {{ loop.index0 }}"', finder_template)
        finder_styles = read("app/static/css/emergency-finder.css")
        for token in ("@keyframes facility-in", "--facility-index", "prefers-reduced-motion"):
            self.assertIn(token, finder_styles)

        map_styles = read("app/static/css/map.css")
        self.assertIn("@keyframes detail-content-in", map_styles)
        map_reduced = map_styles[map_styles.find("@media (prefers-reduced-motion: reduce)"):]
        self.assertIn(".detail-content", map_reduced[:500])

        auth_styles = read("app/static/css/auth.css")
        self.assertIn("@keyframes auth-card-in", auth_styles)
        auth_reduced = auth_styles[auth_styles.rfind("@media (prefers-reduced-motion: reduce)"):]
        self.assertIn(".login-card", auth_reduced)
        self.assertIn("animation: none", auth_reduced)

    def test_lucide_icon_selectors_cover_replaced_svg_tags(self):
        checks = {
            "app/static/css/first_aid.css": (
                ".search-box > i,\n.search-box > svg {",
                ".icon-badge i,\n.icon-badge svg {",
                ".scope-icon i,\n.scope-icon svg {",
            ),
            "app/static/css/prescription-checker.css": (
                ".consult-advisory i,\n.consult-advisory svg {",
            ),
        }
        for path, tokens in checks.items():
            styles = read(path)
            for token in tokens:
                self.assertIn(token, styles)

    def test_base_focus_visible_and_reduced_motion_baselines(self):
        base_css = read("app/static/css/base.css")
        for token in (
            ":focus-visible",
            "prefers-reduced-motion: reduce",
            "animation-duration: 0.01ms",
            "transition-duration: 0.01ms",
        ):
            self.assertIn(token, base_css)


    def test_signup_script_survives_missing_lucide_cdn(self):
        script = read("app/static/js/signup.js")
        template = read("app/templates/signup.html")
        self.assertNotRegex(script, r"(?m)^lucide\.createIcons\(\)")
        self.assertIn("if (window.lucide) {\n  lucide.createIcons();", script)
        self.assertIn(
            "if (window.lucide) {\n      lucide.createIcons({ nodes: [button.firstElementChild] });",
            script,
        )
        self.assertIn("if (window.lucide) {\n      lucide.createIcons();", template)


class HomepageMediBotCardTests(unittest.TestCase):
    def test_homepage_medibot_card_opens_the_shared_chat(self):
        homepage = read("app/templates/homepage.html")
        self.assertIn(
            '<button\n'
            '            type="button"\n'
            '            class="feature-card"\n'
            '            data-medibot-open\n'
            '            aria-controls="medibotPanel"\n'
            '          >',
            homepage,
        )
        self.assertIn("MediBot Assistant", homepage)

        script = read("app/static/js/medibot.js")
        self.assertIn('querySelectorAll("[data-medibot-open]")', script)
        self.assertIn("setOpen(true);", script)

        styles = read("app/static/css/homepage.css")
        for token in (
            "button.feature-card {",
            "button.feature-card:hover",
            "button.feature-card:active",
        ):
            self.assertIn(token, styles)


if __name__ == "__main__":
    unittest.main()
