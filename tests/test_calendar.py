import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from app.extensions import csrf, limiter
from app.models.calendar_model import CalendarModel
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
                ("/contact", "contact", "contact"),
                ("/privacy-policy", "privacy", "privacy"),
                ("/terms-of-use", "terms", "terms"),
                ("/first-aid", "first_aid", "first-aid"),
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
        _stub_blueprint(
            "map",
            [
                ("/map", "facility_map", "map"),
                ("/hospitalsearch", "hospital_search", "hospitalsearch"),
            ],
        )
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
        _stub_blueprint("feedback", [("/feedback", "index", "feedback")])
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
        _stub_blueprint(
            "medicine_reminder",
            [("/medicine-reminder", "index", "medicine-reminder")],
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
        appointments_patch = patch(
            "app.controllers.calendar_controller.DoctorModel.appointments_for",
            return_value=[],
        )
        events_patch = patch(
            "app.controllers.calendar_controller.CalendarModel.events_for_user",
            return_value=[],
        )
        self.appointments = appointments_patch.start()
        self.events = events_patch.start()
        self.addCleanup(appointments_patch.stop)
        self.addCleanup(events_patch.stop)

    def _login(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

    def _sample_appointment(self):
        return {
            "id": 11,
            "appointment_date": "2026-12-24",
            "appointment_time": "10:30 AM",
            "consultation_type": "In-person OPD",
            "fee_label": "$50 / Rs. 1,500",
            "status": "Demo Reserved",
            "doctor_name": "Dr. Aarav Shrestha",
            "specialty": "General Medicine",
            "hospital_name": "Patan Hospital",
        }

    def _sample_event(self):
        return {
            "id": 5,
            "user_id": 1,
            "event_type": "reminder",
            "title": "Take Metformin 500 mg",
            "category": "Medicine",
            "event_date": date(2026, 12, 25),
            "start_time": "08:00",
            "end_time": "08:15",
            "provider": "Self-administered",
            "location": "Home",
            "reminder": "At time",
            "notes": "Take with breakfast.",
            "status": "Active",
            "created_at": None,
        }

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
        self.assertNotIn("resetDemoBtn", html)
        self.assertNotIn("Prototype · sample schedule", html)

    def test_calendar_loads_appointments_and_events_from_the_database(self):
        self._login()
        self.appointments.return_value = [self._sample_appointment()]
        self.events.return_value = [self._sample_event()]

        response = self.client.get("/calendar")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("window.INITIAL_CALENDAR_EVENTS", html)
        self.assertIn("window.CSRF_TOKEN", html)
        self.assertIn("In-person OPD with Dr. Aarav Shrestha", html)
        self.assertIn("Take Metformin 500 mg", html)
        self.assertIn("appointment-11", html)
        self.assertIn("custom-5", html)
        self.assertIn("2026-12-24", html)
        self.assertEqual(self.appointments.call_args.args, (1,))
        self.assertEqual(self.events.call_args.args, (1,))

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


class CalendarApiTests(unittest.TestCase):
    def setUp(self):
        self.app = create_calendar_app()
        self.client = self.app.test_client()
        notification_patch = patch(
            "app.models.notification_model.NotificationModel."
            "replace_calendar_event"
        )
        self.replace_calendar_event = notification_patch.start()
        self.addCleanup(notification_patch.stop)

    def _login(self, user_id=7):
        with self.client.session_transaction() as session:
            session["user_id"] = user_id
            session["user_name"] = "Asha Rai"

    def _valid_payload(self, **overrides):
        payload = {
            "type": "reminder",
            "title": "Take medicine",
            "category": "Medicine",
            "date": "2026-12-25",
            "start": "8:00",
            "end": "",
            "provider": "",
            "location": "Home",
            "reminder": "At time",
            "notes": "",
            "status": "",
        }
        payload.update(overrides)
        return payload

    def _row(self, **overrides):
        row = {
            "id": 12,
            "user_id": 7,
            "event_type": "reminder",
            "title": "Take medicine",
            "category": "Medicine",
            "event_date": date(2026, 12, 25),
            "start_time": "08:00",
            "end_time": None,
            "provider": "",
            "location": "Home",
            "reminder": "At time",
            "notes": "",
            "status": "Active",
            "created_at": None,
        }
        row.update(overrides)
        return row

    def test_calendar_api_requires_login(self):
        for method, path in (
            ("GET", "/api/calendar/events"),
            ("POST", "/api/calendar/events"),
            ("PUT", "/api/calendar/events/12"),
            ("DELETE", "/api/calendar/events/12"),
        ):
            with self.subTest(method=method, path=path):
                response = self.client.open(path, method=method, json={})
                self.assertEqual(response.status_code, 401)
                self.assertIn("error", response.get_json())

    @patch("app.controllers.calendar_controller.DoctorModel.appointments_for")
    @patch("app.controllers.calendar_controller.CalendarModel.events_for_user")
    def test_list_events_merges_appointments_and_saved_events(
        self, events_for_user, appointments_for
    ):
        self._login()
        appointments_for.return_value = [
            {
                "id": 11,
                "appointment_date": "2026-12-24",
                "appointment_time": "10:30 AM",
                "consultation_type": "In-person OPD",
                "fee_label": "$50 / Rs. 1,500",
                "status": "Demo Reserved",
                "doctor_name": "Dr. Aarav Shrestha",
                "specialty": "General Medicine",
                "hospital_name": "Patan Hospital",
            }
        ]
        events_for_user.return_value = [self._row()]

        response = self.client.get("/api/calendar/events")

        self.assertEqual(response.status_code, 200)
        events = response.get_json()["events"]
        self.assertEqual([event["id"] for event in events], ["appointment-11", "custom-12"])
        appointment = events[0]
        self.assertEqual(appointment["date"], "2026-12-24")
        self.assertEqual(appointment["start"], "10:30")
        self.assertEqual(appointment["provider"], "Dr. Aarav Shrestha")
        self.assertEqual(appointment["location"], "Patan Hospital")
        self.assertFalse(appointment["editable"])
        self.assertEqual(appointment["source"], "appointment")
        self.assertTrue(events[1]["editable"])
        self.assertEqual(events[1]["source"], "custom")

    @patch("app.controllers.calendar_controller.CalendarModel.create_event")
    def test_create_event_normalizes_and_scopes_to_the_logged_in_user(self, create):
        self._login(user_id=7)
        create.return_value = self._row()

        response = self.client.post(
            "/api/calendar/events",
            json=self._valid_payload(),
        )

        self.assertEqual(response.status_code, 201)
        create.assert_called_once_with(
            7,
            {
                "type": "reminder",
                "title": "Take medicine",
                "category": "Medicine",
                "date": "2026-12-25",
                "start": "08:00",
                "end": "",
                "provider": "",
                "location": "Home",
                "reminder": "At time",
                "notes": "",
                "status": "Active",
            },
        )
        event = response.get_json()["event"]
        self.assertEqual(event["id"], "custom-12")
        self.assertEqual(event["date"], "2026-12-25")
        self.assertEqual(event["record_id"], 12)

    @patch("app.controllers.calendar_controller.CalendarModel.create_event")
    def test_create_event_rejects_invalid_payloads(self, create):
        self._login()
        cases = (
            ("missing title", {"title": ""}),
            ("bad type", {"type": "meeting"}),
            ("bad date", {"date": "2026-02-31"}),
            ("bad start", {"start": "25:00"}),
            ("end before start", {"start": "10:00", "end": "09:00"}),
            ("bad end", {"end": "noon"}),
            ("title too long", {"title": "a" * 81}),
        )
        for label, overrides in cases:
            with self.subTest(case=label):
                response = self.client.post(
                    "/api/calendar/events",
                    json=self._valid_payload(**overrides),
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.get_json())
        create.assert_not_called()

    @patch("app.controllers.calendar_controller.CalendarModel.update_event")
    def test_update_event_updates_the_users_record(self, update):
        self._login(user_id=7)
        update.return_value = self._row(title="Updated reminder")

        payload = self._valid_payload(title="Updated reminder", status="Completed")
        response = self.client.put("/api/calendar/events/12", json=payload)

        self.assertEqual(response.status_code, 200)
        args = update.call_args.args
        self.assertEqual(args[0], 12)
        self.assertEqual(args[1], 7)
        self.assertEqual(args[2]["title"], "Updated reminder")
        self.assertEqual(args[2]["status"], "Completed")
        self.assertEqual(response.get_json()["event"]["title"], "Updated reminder")

    @patch("app.controllers.calendar_controller.CalendarModel.create_event")
    def test_create_event_schedules_blood_test_reminder_notification(self, create):
        self._login(user_id=7)
        target = date.today() + timedelta(days=2)
        create.return_value = self._row(
            id=12,
            event_type="appointment",
            title="Blood test",
            category="Lab",
            event_date=target,
            start_time="09:00",
            provider="",
            location="City Lab",
            reminder="30 minutes before",
            status="Confirmed",
        )
        payload = self._valid_payload(
            type="appointment",
            title="Blood test",
            category="Lab",
            date=target.isoformat(),
            start="09:00",
            provider="",
            location="City Lab",
            reminder="30 minutes before",
            status="",
        )

        response = self.client.post("/api/calendar/events", json=payload)

        self.assertEqual(response.status_code, 201)
        replace = self.replace_calendar_event
        replace.assert_called_once()
        user_id, event_id, items = replace.call_args.args
        self.assertEqual((user_id, event_id), (7, 12))
        self.assertEqual(len(items), 2)
        date_label = target.strftime("%d %b %Y")
        scheduled, reminder = items
        self.assertEqual(scheduled["status"], "Scheduled")
        self.assertEqual(
            scheduled["message"],
            f"Blood test is scheduled for {date_label} at 9:00 AM.",
        )
        self.assertIsNone(scheduled["created_at"])
        expected_due = datetime(target.year, target.month, target.day, 8, 30)
        self.assertEqual(reminder["status"], "Reminder")
        self.assertEqual(
            reminder["message"],
            f"Reminder: Blood test is on {date_label} at 9:00 AM.",
        )
        self.assertEqual(reminder["created_at"], expected_due)
        for item in items:
            self.assertEqual(item["category"], "direct")
            self.assertEqual(item["link"], "/calendar")

    @patch("app.controllers.calendar_controller.CalendarModel.create_event")
    def test_event_without_reminder_choice_schedules_at_event_time(self, create):
        self._login(user_id=7)
        target = date.today() + timedelta(days=3)
        create.return_value = self._row(
            id=12,
            event_type="appointment",
            title="Blood test",
            category="Lab",
            event_date=target,
            start_time="10:15",
            reminder="",
            status="Confirmed",
        )
        payload = self._valid_payload(
            type="appointment",
            title="Blood test",
            category="Lab",
            date=target.isoformat(),
            start="10:15",
            reminder="",
            status="",
        )

        response = self.client.post("/api/calendar/events", json=payload)

        self.assertEqual(response.status_code, 201)
        _, _, items = self.replace_calendar_event.call_args.args
        self.assertEqual(len(items), 2)
        expected_due = datetime(target.year, target.month, target.day, 10, 15)
        self.assertEqual(items[1]["created_at"], expected_due)

    @patch("app.controllers.calendar_controller.CalendarModel.create_event")
    def test_past_event_creates_one_immediate_reminder_notification(self, create):
        self._login(user_id=7)
        target = date.today() - timedelta(days=1)
        create.return_value = self._row(
            id=12,
            event_type="appointment",
            title="Blood test",
            event_date=target,
            start_time="09:00",
            reminder="At time",
            status="Confirmed",
        )
        payload = self._valid_payload(
            type="appointment",
            title="Blood test",
            date=target.isoformat(),
            start="09:00",
            reminder="At time",
            status="",
        )

        response = self.client.post("/api/calendar/events", json=payload)

        self.assertEqual(response.status_code, 201)
        _, _, items = self.replace_calendar_event.call_args.args
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["status"], "Reminder")
        self.assertIsNone(items[0]["created_at"])
        self.assertIn("Blood test", items[0]["message"])

    @patch("app.controllers.calendar_controller.CalendarModel.create_event")
    def test_notification_failure_does_not_block_saving_event(self, create):
        self._login(user_id=7)
        self.replace_calendar_event.side_effect = RuntimeError("db down")
        create.return_value = self._row()

        with patch.object(self.app.logger, "exception") as log_exception:
            response = self.client.post(
                "/api/calendar/events", json=self._valid_payload()
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["event"]["record_id"], 12)
        log_exception.assert_called_once_with(
            "Could not sync calendar notifications."
        )

    @patch("app.controllers.calendar_controller.CalendarModel.update_event")
    def test_completing_event_clears_its_calendar_notifications(self, update):
        self._login(user_id=7)
        update.return_value = self._row(status="Completed")

        response = self.client.put(
            "/api/calendar/events/12",
            json=self._valid_payload(status="Completed"),
        )

        self.assertEqual(response.status_code, 200)
        self.replace_calendar_event.assert_called_once_with(
            7, 12, []
        )

    @patch("app.controllers.calendar_controller.CalendarModel.update_event")
    def test_update_event_returns_404_when_not_owned(self, update):
        self._login()
        update.return_value = None

        response = self.client.patch(
            "/api/calendar/events/99",
            json=self._valid_payload(),
        )

        self.assertEqual(response.status_code, 404)

    @patch("app.controllers.calendar_controller.CalendarModel.delete_event")
    def test_delete_event_scopes_to_the_logged_in_user(self, delete):
        self._login(user_id=7)
        delete.return_value = True

        response = self.client.delete("/api/calendar/events/12")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"deleted": True})
        delete.assert_called_once_with(12, 7)
        self.replace_calendar_event.assert_called_once_with(
            7, 12, []
        )

    @patch("app.controllers.calendar_controller.CalendarModel.delete_event")
    def test_delete_event_returns_404_when_not_owned(self, delete):
        self._login()
        delete.return_value = False

        response = self.client.delete("/api/calendar/events/99")

        self.assertEqual(response.status_code, 404)


class CalendarModelTests(unittest.TestCase):
    def test_queries_scope_events_to_the_user(self):
        calls = []

        class FakeDatabase:
            def fetch_all(self, query, params=None):
                calls.append((query, params))
                return []

            def fetch_one(self, query, params=None):
                calls.append((query, params))
                if "SELECT id FROM calendar_events" in query:
                    return {"id": 5}
                if "SELECT id, user_id" in query:
                    return {"id": 5}
                return None

            def execute(self, query, params=None):
                calls.append((query, params))
                return 1

            def close(self):
                pass

        with patch("app.models.calendar_model.Database", return_value=FakeDatabase()):
            model = CalendarModel()
            model.events_for_user(42)
            model.find_for_user(5, 42)
            model.update_event(5, 42, {
                "type": "appointment",
                "title": "Check-up",
                "category": "Check-up",
                "date": "2026-12-28",
                "start": "09:00",
                "end": "",
                "provider": "",
                "location": "",
                "reminder": "",
                "notes": "",
                "status": "Confirmed",
            })
            model.delete_event(5, 42)

        self.assertIn("WHERE user_id = %s", calls[0][0])
        self.assertEqual(calls[0][1], (42,))
        self.assertIn("WHERE id = %s AND user_id = %s", calls[1][0])
        self.assertEqual(calls[1][1], (5, 42))
        updates = [call for call in calls if call[0].lstrip().startswith("UPDATE")]
        deletes = [call for call in calls if call[0].lstrip().startswith("DELETE")]
        self.assertEqual(len(updates), 1)
        self.assertEqual(updates[0][1][-2:], (5, 42))
        self.assertEqual(len(deletes), 1)
        self.assertEqual(deletes[0][1], (5, 42))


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

    def test_script_loads_database_events_instead_of_samples(self):
        self.assertIn("window.INITIAL_CALENDAR_EVENTS", self.script)
        self.assertIn("/api/calendar/events", self.script)
        self.assertIn("function loadInitialEvents(", self.script)
        self.assertIn("function apiRequest(", self.script)
        self.assertIn("X-CSRFToken", self.script)
        self.assertIn("method: \"POST\"", self.script)
        self.assertIn("method: \"PUT\"", self.script)
        self.assertIn("method: \"DELETE\"", self.script)
        self.assertNotIn("sampleEvents", self.script)
        self.assertNotIn("localStorage", self.script)
        self.assertNotIn("seed-past", self.script)

    def test_script_displays_appointments_and_reminders_on_dates(self):
        self.assertIn('raw.type === "reminder"', self.script)
        self.assertIn('"appointment"', self.script)
        self.assertIn("function eventsForDate(", self.script)
        self.assertIn("data-event-id=", self.script)

    def test_clicking_an_event_opens_full_details(self):
        self.assertIn("function openDetail(", self.script)
        self.assertIn("function detailHtml(", self.script)
        self.assertIn('data-event-id', self.script)
        self.assertIn("detailModal", self.script)
        self.assertIn("detailBody", self.script)
        self.assertIn("event.editable", self.script)
        self.assertIn("Booked appointment", self.script)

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

    def test_script_skips_closed_events_in_upcoming_sidebar(self):
        self.assertIn("!isClosedStatus(event.status)", self.script)

    def test_day_navigation_moves_focus_into_day_view(self):
        self.assertIn("function focusDayView(", self.script)
        self.assertIn("focusDayView();", self.script)
        self.assertIn("Show all ${dayEvents.length} events on", self.script)

    def test_script_handles_forms_modals_and_persistence(self):
        self.assertIn("function fillForm(", self.script)
        self.assertIn("function openModal(", self.script)
        self.assertIn("function closeModals(", self.script)
        self.assertIn('addEventListener("submit"', self.script)
        self.assertIn("Escape", self.script)
        self.assertIn("const payload = {", self.script)

    def test_styles_cover_responsive_and_reduced_motion(self):
        self.assertIn("@media (max-width: 1240px)", self.styles)
        self.assertIn("@media (max-width: 760px)", self.styles)
        self.assertIn("@media (max-width: 520px)", self.styles)
        self.assertIn("@media (prefers-reduced-motion: reduce)", self.styles)


if __name__ == "__main__":
    unittest.main()
