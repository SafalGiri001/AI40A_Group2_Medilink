import re
import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask, url_for

from app.extensions import csrf, limiter
from app.routes.dashboard_routes import DashboardRoutes


ROOT = Path(__file__).resolve().parents[1]

SLIDE_COUNT = 4

# The slider may only send people to destinations the project already serves.
EXPECTED_CALL_TO_ACTIONS = [
    ("doctors.search", "Browse doctors"),
    ("map.facility_map", "Open the map"),
    ("prescription_records.dashboard", "View records"),
    ("prescriptions.checker", "Open the checker"),
]


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)

    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)

    return bp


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
        _stub_blueprint("calendar", [("/calendar", "index", "calendar")])
    )
    app.register_blueprint(
        _stub_blueprint("map", [("/map", "facility_map", "map")])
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

    dashboard_routes = DashboardRoutes()
    dashboard_routes.register()
    app.register_blueprint(dashboard_routes.bp)

    return app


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
        self.assertIn("(nextIndex + slides.length) % slides.length", self.script)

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

    def test_stylesheet_marks_the_current_dot(self):
        self.assertIn('.slider-dot[aria-current="true"]', self.styles)

    def test_stylesheet_honours_reduced_motion(self):
        reduced = self.styles.split("prefers-reduced-motion: reduce", 1)[1]

        for selector in (".slider-track", ".slider-arrow", ".slider-dot"):
            with self.subTest(selector=selector):
                self.assertIn(selector, reduced)


if __name__ == "__main__":
    unittest.main()
