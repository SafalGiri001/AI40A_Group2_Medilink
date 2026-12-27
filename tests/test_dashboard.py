import re
import unittest
from datetime import datetime as real_datetime
from datetime import time, timedelta
from pathlib import Path
from unittest.mock import patch

from flask import Flask, url_for

from app.controllers.dashboard_controller import (
    _next_appointment_iso,
    _parse_time_24h,
)
from app.extensions import csrf, limiter
from app.routes.dashboard_routes import DashboardRoutes
from tests.auth_helpers import inject_current_year, stub_blueprint


ROOT = Path(__file__).resolve().parents[1]

SLIDE_COUNT = 4

# The slider may only send people to destinations the project already serves.
EXPECTED_CALL_TO_ACTIONS = [
    ("doctors.search", "Browse doctors"),
    ("map.facility_map", "Open the map"),
    ("prescription_records.dashboard", "View records"),
    ("prescriptions.checker", "Open the checker"),
]


def create_dashboard_app():
    app = Flask(
        "medilink-dashboard-slider-tests",
        template_folder=str(ROOT / "app" / "templates"),
        static_folder=str(ROOT / "app" / "static"),
    )
    app.secret_key = "test-secret"
    app.config["WTF_CSRF_ENABLED"] = False
    app.config["RATELIMIT_ENABLED"] = False
    csrf.init_app(app)
    limiter.init_app(app)

    app.context_processor(inject_current_year)

    app.register_blueprint(
        stub_blueprint(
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
        stub_blueprint(
            "auth",
            [
                ("/login", "login", "login"),
                ("/signup", "signup", "signup"),
                ("/logout", "logout", "logout"),
            ],
        )
    )
    app.register_blueprint(
        stub_blueprint("doctors", [("/doctors", "search", "doctors")])
    )
    app.register_blueprint(
        stub_blueprint(
            "map",
            [
                ("/map", "facility_map", "map"),
                ("/hospitalsearch", "hospital_search", "hospitalsearch"),
            ],
        )
    )
    app.register_blueprint(
        stub_blueprint("profile", [("/profile", "profile", "profile")])
    )
    app.register_blueprint(
        stub_blueprint(
            "prescriptions",
            [("/prescription-checker", "checker", "prescription-checker")],
        )
    )
    app.register_blueprint(
        stub_blueprint(
            "prescription_records",
            [("/prescriptions", "dashboard", "prescriptions")],
        )
    )
    app.register_blueprint(
        stub_blueprint("vault", [("/vault", "vault", "vault")])
    )
    app.register_blueprint(
        stub_blueprint(
            "health_history",
            [("/health-history", "index", "health-history")],
        )
    )
    app.register_blueprint(
        stub_blueprint("calendar", [("/calendar", "index", "calendar")])
    )
    app.register_blueprint(
        stub_blueprint(
            "medicine_reminder",
            [("/medicine-reminder", "index", "medicine-reminder")],
        )
    )
    app.register_blueprint(
        stub_blueprint(
            "emergency",
            [
                ("/emergency-contact", "emergency_contact", "emergency-contact"),
                ("/emergency-support", "emergency_support", "emergency-support"),
                ("/emergencyfinder", "emergency_finder", "emergency-finder"),
                ("/emergency-qr", "emergency_qr", "emergency-qr"),
            ],
        )
    )
    app.register_blueprint(
        stub_blueprint("feedback", [("/feedback", "index", "feedback")])
    )

    dashboard_routes = DashboardRoutes()
    dashboard_routes.register()
    app.register_blueprint(dashboard_routes.bp)

    return app


class DashboardPageTests(unittest.TestCase):
    def setUp(self):
        self.app = create_dashboard_app()
        self.client = self.app.test_client()

    def test_dashboard_requires_login(self):
        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_dashboard_uses_time_of_day_greeting_and_real_links(self):
        cases = [
            (real_datetime(2026, 12, 14, 9, 0), "Good morning"),
            (real_datetime(2026, 12, 14, 14, 0), "Good afternoon"),
            (real_datetime(2026, 12, 14, 20, 0), "Good evening"),
        ]

        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

        for now, expected_greeting in cases:
            with self.subTest(greeting=expected_greeting):
                with patch("app.controllers.dashboard_controller.datetime") as dt, patch(
                    "app.controllers.dashboard_controller.VaultModel.records_for_user",
                    return_value=[],
                ), patch(
                    "app.controllers.dashboard_controller.PrescriptionModel.active_for_user",
                    return_value=[],
                ), patch(
                    "app.controllers.dashboard_controller.DoctorModel.appointments_for",
                    return_value=[],
                ):
                    dt.now.return_value = now
                    response = self.client.get("/dashboard")

                self.assertEqual(response.status_code, 200)
                self.assertIn(f"{expected_greeting}, Asha Rai".encode(), response.data)
                self.assertNotIn(b'href="#"', response.data)

    def test_dashboard_renders_user_reports_prescriptions_and_appointments(self):
        upcoming_date = (real_datetime.now().date() + timedelta(days=3)).isoformat()
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

        with patch(
            "app.controllers.dashboard_controller.VaultModel.records_for_user",
            return_value=[
                {
                    "id": 1,
                    "title": "Blood test report",
                    "record_type": "Laboratory report",
                    "facility": "City Care Hospital",
                    "record_date": "2025-08-12",
                    "ocr_status": "indexed",
                }
            ],
        ), patch(
            "app.controllers.dashboard_controller.PrescriptionModel.active_for_user",
            return_value=[
                {
                    "id": 1,
                    "medicine_name": "Atorvastatin",
                    "dosage": "10 mg",
                    "frequency": "Once daily at night",
                    "prescribed_by": "Dr. Aarav Shrestha",
                    "prescribed_date": "2025-08-12",
                    "status": "active",
                }
            ],
        ), patch(
            "app.controllers.dashboard_controller.DoctorModel.appointments_for",
            return_value=[
                {
                    "id": 1,
                    "appointment_date": upcoming_date,
                    "appointment_time": "09:00 AM",
                    "consultation_type": "OPD Consultation",
                    "doctor_name": "Dr. Sunita Maharjan",
                    "hospital_name": "City General Hospital",
                    "status": "Confirmed",
                }
            ],
        ):
            response = self.client.get("/dashboard")

        html = response.data.decode()
        self.assertEqual(response.status_code, 200)
        self.assertIn("Blood test report", html)
        self.assertIn("Atorvastatin", html)
        self.assertIn("Dr. Sunita Maharjan", html)
        self.assertIn("City General Hospital", html)
        self.assertIn("12 Aug 2025", html)
        self.assertIn("Next:", html)
        self.assertNotIn("not available yet", html)
        self.assertNotIn('href="#"', html)


class DashboardSliderMarkupTests(unittest.TestCase):
    def setUp(self):
        self.app = create_dashboard_app()
        self.client = self.app.test_client()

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
        self.html = response.get_data(as_text=True)

    def slider_html(self):
        match = re.search(
            r'<section\s+class="slider".*?</section>', self.html, re.S
        )
        self.assertIsNotNone(match)
        return match.group(0)

    def test_carousel_is_labelled_for_assistive_technology(self):
        slider = self.slider_html()

        self.assertIn('id="dashboardSlider"', slider)
        self.assertIn('aria-roledescription="carousel"', slider)
        self.assertIn('aria-label="Getting started with MediLink"', slider)

    def test_every_slide_is_announced_with_its_position(self):
        slider = self.slider_html()

        for position in range(1, SLIDE_COUNT + 1):
            with self.subTest(position=position):
                self.assertIn(
                    f'aria-roledescription="slide" aria-label="{position} of {SLIDE_COUNT}"',
                    slider,
                )

        self.assertEqual(slider.count('class="slider-slide"'), SLIDE_COUNT)

    def test_call_to_actions_only_use_existing_destinations(self):
        slider = self.slider_html()
        anchors = [
            (href, re.sub(r"<[^>]+>", "", body).strip())
            for href, body in re.findall(
                r'<a\s[^>]*href="([^"]*)"[^>]*>(.*?)</a>', slider, re.S
            )
        ]

        self.assertEqual(len(anchors), SLIDE_COUNT)

        with self.app.test_request_context():
            for endpoint, label in EXPECTED_CALL_TO_ACTIONS:
                with self.subTest(destination=label):
                    href = url_for(endpoint)
                    self.assertIn(href, [anchor[0] for anchor in anchors])
                    self.assertIn(
                        label, [anchor[1] for anchor in anchors if anchor[0] == href][0]
                    )

        for href, _ in anchors:
            self.assertNotIn("#", href)
            self.assertNotIn("javascript:", href)

    def test_off_screen_slides_are_inert_without_javascript(self):
        slider = self.slider_html()

        # Slide one is readable and reachable when the script never runs; the
        # rest stay out of the tab order until they are on screen.
        self.assertEqual(slider.count("inert"), SLIDE_COUNT - 1)

    def test_controls_are_labelled_buttons(self):
        slider = self.slider_html()

        self.assertIn(
            '<button type="button" class="slider-arrow" data-slider-prev '
            'aria-label="Previous slide">',
            slider,
        )
        self.assertIn(
            '<button type="button" class="slider-arrow" data-slider-next '
            'aria-label="Next slide">',
            slider,
        )

        for position in range(SLIDE_COUNT):
            with self.subTest(position=position):
                self.assertIn(f'data-slider-dot="{position}"', slider)
                self.assertIn(f'aria-label="Slide {position + 1}"', slider)

    def test_first_dot_is_the_only_current_slide(self):
        slider = self.slider_html()

        self.assertEqual(slider.count('aria-current="true"'), 1)
        self.assertIn(
            'data-slider-dot="0" aria-label="Slide 1" aria-current="true"',
            slider,
        )

    def test_dashboard_loads_the_slider_script(self):
        self.assertIn("js/dashboard-slider.js", self.html)


class DashboardSliderAssetTests(unittest.TestCase):
    """The suite has no browser, so the required behaviours are asserted
    against the shipped assets."""

    def setUp(self):
        self.script = (
            ROOT / "app" / "static" / "js" / "dashboard-slider.js"
        ).read_text(encoding="utf-8")
        self.styles = (ROOT / "app" / "static" / "css" / "dashboard.css").read_text(
            encoding="utf-8"
        )

    def test_script_supports_every_control(self):
        self.assertIn("[data-slider-prev]", self.script)
        self.assertIn("[data-slider-next]", self.script)
        self.assertIn("[data-slider-dot]", self.script)
        self.assertIn("ArrowLeft", self.script)
        self.assertIn("ArrowRight", self.script)
        self.assertIn("pointerdown", self.script)
        self.assertIn("pointerup", self.script)

    def test_script_keeps_off_screen_slides_out_of_the_tab_order(self):
        self.assertIn('setAttribute("inert", "")', self.script)
        self.assertIn('removeAttribute("inert")', self.script)
        self.assertIn('setAttribute("aria-current", "true")', self.script)
        self.assertIn("removeAttribute(\"aria-current\")", self.script)

    def test_script_wraps_in_both_directions(self):
        self.assertIn("cloneNode(true)", self.script)
        self.assertIn("track.prepend(createClone(slides[count - 1]))", self.script)
        self.assertIn("track.append(createClone(slides[0]))", self.script)
        self.assertIn('addEventListener("transitionend"', self.script)
        self.assertIn("is-instant", self.script)

    def test_script_hides_cloned_slides_from_assistive_technology(self):
        self.assertIn('clone.setAttribute("aria-hidden", "true")', self.script)
        self.assertIn('clone.setAttribute("inert", "")', self.script)
        self.assertIn('element.setAttribute("tabindex", "-1")', self.script)

    def test_script_scales_transition_time_with_distance(self):
        self.assertIn("SLIDE_DURATION_MS = 650", self.script)
        self.assertIn('"--slider-duration"', self.script)
        self.assertIn("SLIDE_DURATION_MS * steps", self.script)

    def test_script_does_not_autoplay(self):
        self.assertNotIn("setInterval", self.script)
        self.assertNotIn("setTimeout", self.script)
        self.assertNotIn("requestAnimationFrame", self.script)

    def test_script_ignores_mouse_drags(self):
        self.assertIn('event.pointerType === "mouse"', self.script)

    def test_stylesheet_moves_the_track_by_one_slide(self):
        self.assertIn("overflow: hidden", self.styles)
        self.assertIn(
            "translateX(calc(var(--slider-index, 0) * -100%))", self.styles
        )
        self.assertIn("flex: 0 0 100%", self.styles)
        self.assertIn(".slider-track.is-instant", self.styles)
        self.assertIn("--slider-duration: 650ms", self.styles)
        self.assertIn(
            "--slider-ease: cubic-bezier(0.65, 0, 0.35, 1)", self.styles
        )
        self.assertIn(
            "transition: transform var(--slider-duration) var(--slider-ease)",
            self.styles,
        )

    def test_stylesheet_marks_the_current_dot(self):
        self.assertIn('.slider-dot[aria-current="true"]', self.styles)

    def test_stylesheet_does_not_animate_the_dot_width(self):
        self.assertNotIn("transition: width", self.styles)

    def test_stylesheet_honours_reduced_motion(self):
        reduced = self.styles.split("prefers-reduced-motion: reduce", 1)[1]

        for selector in (".slider-track", ".slider-arrow", ".slider-dot"):
            with self.subTest(selector=selector):
                self.assertIn(selector, reduced)


class DashboardLiveWidgetTests(unittest.TestCase):
    def setUp(self):
        self.app = create_dashboard_app()
        self.client = self.app.test_client()

        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

    def _dashboard_html(self, now, records=None, prescriptions=None, appointments=None):
        with patch("app.controllers.dashboard_controller.datetime") as dt, patch(
            "app.controllers.dashboard_controller.VaultModel.records_for_user",
            return_value=records or [],
        ), patch(
            "app.controllers.dashboard_controller.PrescriptionModel.active_for_user",
            return_value=prescriptions or [],
        ), patch(
            "app.controllers.dashboard_controller.DoctorModel.appointments_for",
            return_value=appointments or [],
        ):
            dt.now.return_value = now
            response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 200)
        return response.get_data(as_text=True)

    def test_live_clock_renders_server_time_and_date(self):
        html = self._dashboard_html(real_datetime(2026, 12, 14, 9, 5))

        self.assertIn('id="liveClock"', html)
        self.assertIn('datetime="2026-12-14"', html)
        self.assertIn(">9:05 AM<", html)
        self.assertIn('data-greeting="Good morning"', html)
        self.assertIn('data-user-name="Asha Rai"', html)

    def test_kpi_counters_are_marked_for_the_live_script(self):
        html = self._dashboard_html(
            real_datetime(2026, 12, 14, 9, 5),
            records=[
                {
                    "id": 1,
                    "title": "Blood test report",
                    "record_type": "Laboratory report",
                    "facility": "City Care Hospital",
                    "record_date": "2025-08-12",
                }
            ],
            prescriptions=[
                {
                    "id": 1,
                    "medicine_name": "Atorvastatin",
                    "dosage": "10 mg",
                    "frequency": "Once daily at night",
                    "prescribed_by": "Dr. Aarav Shrestha",
                    "prescribed_date": "2025-08-12",
                    "status": "active",
                }
            ],
        )

        self.assertEqual(html.count('data-count-to="0"'), 1)
        self.assertEqual(html.count('data-count-to="1"'), 2)
        self.assertIn("js/dashboard-live.js", html)

    def test_countdown_targets_the_next_appointment_iso_time(self):
        today = real_datetime.now().date()
        upcoming_date = (today + timedelta(days=3)).isoformat()
        html = self._dashboard_html(
            real_datetime.combine(today, time(9, 5)),
            appointments=[
                {
                    "id": 1,
                    "appointment_date": upcoming_date,
                    "appointment_time": "09:00 AM",
                    "consultation_type": "OPD Consultation",
                    "doctor_name": "Dr. Sunita Maharjan",
                    "hospital_name": "City General Hospital",
                    "status": "Confirmed",
                }
            ],
        )

        self.assertIn('id="nextAppointmentCountdown"', html)
        self.assertIn(f'data-next-at="{upcoming_date}T09:00:00"', html)
        self.assertIn("data-countdown-text", html)

    def test_countdown_is_hidden_without_an_upcoming_appointment(self):
        html = self._dashboard_html(real_datetime(2026, 12, 14, 9, 5))

        self.assertNotIn("nextAppointmentCountdown", html)

    def test_time_helper_converts_twelve_hour_values(self):
        cases = {
            "09:00 AM": "09:00",
            "9:15 am": "09:15",
            "12:30 AM": "00:30",
            "12:30 PM": "12:30",
            "7:05 PM": "19:05",
            "18:45": "18:45",
            "": "",
            "25:00": "",
            "9:75": "",
            "soon": "",
        }

        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(_parse_time_24h(raw), expected)

    def test_next_appointment_iso_needs_both_date_and_time(self):
        appointment = {
            "appointment_date": "2026-12-30",
            "appointment_time": "9:15 am",
        }
        self.assertEqual(
            _next_appointment_iso(appointment), "2026-12-30T09:15:00"
        )
        self.assertEqual(
            _next_appointment_iso(
                {"appointment_date": "2026-12-30", "appointment_time": ""}
            ),
            "",
        )
        self.assertEqual(_next_appointment_iso({"appointment_time": "9:15 am"}), "")


class DashboardLiveAssetTests(unittest.TestCase):
    def setUp(self):
        self.script = (
            ROOT / "app" / "static" / "js" / "dashboard-live.js"
        ).read_text(encoding="utf-8")
        self.styles = (ROOT / "app" / "static" / "css" / "dashboard.css").read_text(
            encoding="utf-8"
        )

    def test_script_drives_clock_greeting_counters_and_countdown(self):
        for needle in (
            'getElementById("liveClock")',
            "renderClock",
            "setInterval(renderClock, 15000)",
            "[data-count-to]",
            "requestAnimationFrame",
            'getElementById("nextAppointmentCountdown")',
            "setInterval(renderCountdown, 30000)",
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle, self.script)

    def test_script_honours_reduced_motion(self):
        self.assertIn("reducedMotion", self.script)
        self.assertIn("prefers-reduced-motion: reduce", self.script)

    def test_styles_cover_the_live_widgets(self):
        for selector in (
            ".live-status-pill",
            ".live-clock",
            ".live-dot",
            "@keyframes live-pulse",
            ".kpi-live",
        ):
            with self.subTest(selector=selector):
                self.assertIn(selector, self.styles)

    def test_live_pulse_is_disabled_for_reduced_motion(self):
        reduced = self.styles.split("prefers-reduced-motion: reduce", 1)[1]

        self.assertIn(".live-dot", reduced)
        self.assertIn("animation: none", reduced)


if __name__ == "__main__":
    unittest.main()
