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
        self.assertIn("js/command-palette.js", base)
        self.assertIn("css/command-palette.css", base)
        self.assertIn('partials/command_palette.html', base)

    def test_header_and_footer_mark_current_page(self):
        header = read("app/templates/partials/site_header.html")
        self.assertIn('aria-current="page"', header)
        self.assertIn("data-command-open", header)
        self.assertIn('aria-haspopup="dialog"', header)
        self.assertIn('aria-keyshortcuts="Control+K Meta+K"', header)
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


class CommandPaletteTests(unittest.TestCase):
    def test_command_palette_markup_is_accessible(self):
        partial = read("app/templates/partials/command_palette.html")
        for token in (
            'role="dialog"',
            'aria-modal="true"',
            'role="combobox"',
            'role="listbox"',
            'aria-controls="commandResults"',
            "id=\"commandInput\"",
            "id=\"commandResults\"",
            "id=\"commandStatus\"",
            "data-authenticated",
            "Ctrl/Cmd+K",
        ):
            self.assertIn(token, partial)

    def test_command_palette_script_searches_pages_doctors_and_hospitals(self):
        script = read("app/static/js/command-palette.js")
        for token in (
            "/api/doctors/search?q=",
            "/api/hospitals/search?q=",
            "authenticated",
            "AbortController",
            "medilink:overlayclosed",
            "aria-activedescendant",
            "ArrowDown",
            "ArrowUp",
            "metaKey",
            "event.ctrlKey",
            "isOverlayOpen",
            "window.location.assign",
            "hospitalprofile/trauma/",
        ):
            self.assertIn(token, script)

    def test_command_palette_styles_and_reduced_motion(self):
        css = read("app/static/css/command-palette.css")
        for token in (
            ".command-trigger",
            ".command-overlay",
            ".command-dialog",
            ".command-item.is-active",
            "prefers-reduced-motion",
        ):
            self.assertIn(token, css)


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
            '"open_now": is_open_now(hospital.get("hours_badge") or "")',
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

    def test_base_focus_visible_and_reduced_motion_baselines(self):
        base_css = read("app/static/css/base.css")
        for token in (
            ":focus-visible",
            "prefers-reduced-motion: reduce",
            "animation-duration: 0.01ms",
            "transition-duration: 0.01ms",
        ):
            self.assertIn(token, base_css)


if __name__ == "__main__":
    unittest.main()
