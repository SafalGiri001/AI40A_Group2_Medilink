import unittest
from pathlib import Path

from flask import Blueprint, Flask

from app.extensions import csrf, limiter
from app.routes.calendar_routes import CalendarRoutes


ROOT = Path(__file__).resolve().parents[1]


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)

    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)

    return bp


def create_calendar_app():
    app = Flask(
        "medilink-calendar-tests",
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
        _stub_blueprint("dashboard", [("/dashboard", "dashboard", "dashboard")])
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

    calendar_routes = CalendarRoutes()
    calendar_routes.register()
    app.register_blueprint(calendar_routes.bp)

    return app


class CalendarPageTests(unittest.TestCase):
    def setUp(self):
        self.app = create_calendar_app()
        self.client = self.app.test_client()

    def _login(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

    def test_calendar_requires_login(self):
        response = self.client.get("/calendar")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_calendar_renders_in_the_shared_portal_shell(self):
        self._login()
        response = self.client.get("/calendar")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('class="portal-shell"', html)
        self.assertIn('id="portalMenu"', html)
        self.assertIn('class="top-header"', html)
        self.assertIn('class="page-footer"', html)
        self.assertIn("js/portal-menu.js", html)
        self.assertIn("css/portal.css", html)
        self.assertIn("css/calendar.css", html)
        self.assertIn("js/calendar.js", html)
        self.assertIn("<title>Calendar — MediLink</title>", html)
        self.assertIn(
            'href="/calendar" class="menu-link active" aria-current="page"', html
        )
        self.assertNotIn('href="#"', html)

    def test_markup_contains_the_view_switcher_and_toolbar(self):
        self._login()
        html = self.client.get("/calendar").get_data(as_text=True)

        for expected in (
            'id="todayBtn"',
            'id="prevBtn"',
            'id="nextBtn"',
            'id="rangeTitle"',
            'id="tab-month"',
            'id="tab-week"',
            'id="tab-day"',
            'data-view="month"',
            'data-view="week"',
            'data-view="day"',
            'role="tablist"',
            'id="calendarView"',
            'role="tabpanel"',
            'id="addEventBtn"',
            'id="resetDemoBtn"',
            'id="nextUpCard"',
            'id="comingUpCard"',
        ):
            with self.subTest(selector=expected):
                self.assertIn(expected, html)

    def test_markup_contains_detail_and_form_dialogs(self):
        self._login()
        html = self.client.get("/calendar").get_data(as_text=True)

        for expected in (
            'id="detailModal"',
            'id="detailModalBody"',
            'role="dialog"',
            'aria-modal="true"',
            'id="formModal"',
            'id="eventForm"',
            'id="eventType"',
            'id="eventCategory"',
            'id="eventTitle"',
            'id="eventDate"',
            'id="eventReminder"',
            'id="eventStart"',
            'id="eventEnd"',
            'id="eventProvider"',
            'id="eventLocation"',
            'id="eventNotes"',
            'id="saveEventBtn"',
            'id="calendarToast"',
        ):
            with self.subTest(selector=expected):
                self.assertIn(expected, html)


class CalendarAssetTests(unittest.TestCase):
    """The suite has no browser, so the acceptance criteria are asserted
    against the shipped template, script and stylesheet."""

    def setUp(self):
        self.script = (ROOT / "app" / "static" / "js" / "calendar.js").read_text(
            encoding="utf-8"
        )
        self.styles = (ROOT / "app" / "static" / "css" / "calendar.css").read_text(
            encoding="utf-8"
        )

    def test_script_renders_month_week_and_day_views(self):
        self.assertIn("function monthHtml(", self.script)
        self.assertIn("function weekHtml(", self.script)
        self.assertIn("function dayHtml(", self.script)
        self.assertIn('view: "month"', self.script)
        self.assertIn("function setView(view)", self.script)
        self.assertIn("tab.dataset.view", self.script)
        self.assertIn('"week"', self.script)
        self.assertIn('"day"', self.script)

    def test_script_displays_appointments_and_reminders_on_dates(self):
        self.assertIn("medilink.calendar.events.v1", self.script)
        self.assertIn("function sampleEvents(", self.script)
        self.assertIn('type: "appointment"', self.script)
        self.assertIn('type: "reminder"', self.script)
        self.assertIn("function eventsForDate(", self.script)
        self.assertIn("data-event-id=", self.script)

    def test_clicking_an_event_opens_full_details(self):
        self.assertIn("function openDetail(", self.script)
        self.assertIn("function detailHtml(", self.script)
        self.assertIn('data-event-id', self.script)
        self.assertIn("detailModal", self.script)
        self.assertIn("detailBody", self.script)

    def test_past_events_are_marked_both_in_script_and_styles(self):
        self.assertIn("function isEventPast(", self.script)
        self.assertIn('"is-past"', self.script)
        self.assertIn(".is-past", self.styles)
        self.assertIn(".month-event-chip.is-past", self.styles)
        self.assertIn(".week-event.is-past", self.styles)
        self.assertIn(".day-event-card.is-past", self.styles)
        self.assertIn("line-through", self.styles)

    def test_script_escapes_user_supplied_event_text(self):
        self.assertIn("function escapeHtml(", self.script)
        self.assertIn("window.MediLink.escapeHtml", self.script)
        self.assertIn("escapeHtml(event.title)", self.script)

    def test_script_handles_forms_modals_and_persistence(self):
        self.assertIn("function loadEvents(", self.script)
        self.assertIn("function persistEvents(", self.script)
        self.assertIn("function openModal(", self.script)
        self.assertIn("function closeModals(", self.script)
        self.assertIn('addEventListener("submit"', self.script)
        self.assertIn("Escape", self.script)

    def test_styles_cover_responsive_and_reduced_motion(self):
        self.assertIn("@media (max-width: 1240px)", self.styles)
        self.assertIn("@media (max-width: 760px)", self.styles)
        self.assertIn("@media (max-width: 520px)", self.styles)
        self.assertIn("@media (prefers-reduced-motion: reduce)", self.styles)


if __name__ == "__main__":
    unittest.main()
