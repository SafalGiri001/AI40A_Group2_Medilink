import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from app.extensions import csrf, limiter
from app.models.calendar_model import CalendarModel
from app.routes.calendar_routes import CalendarRoutes
from app.routes.dashboard_routes import DashboardRoutes
from app.utils.follow_up_reminders import (
    FOLLOW_UP_TYPE,
    format_clock,
    reminder_timing,
)


ROOT = Path(__file__).resolve().parents[1]


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)

    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)

    return bp


def create_follow_up_app():
    app = Flask(
        "medilink-follow-up-tests",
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
        _stub_blueprint(
            "doctors",
            [
                ("/doctors", "search", "doctors"),
                ("/doctors/<int:doctor_id>", "doctor_detail", "doctor-detail"),
            ],
        )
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

    calendar_routes = CalendarRoutes()
    calendar_routes.register()
    app.register_blueprint(calendar_routes.bp)

    dashboard_routes = DashboardRoutes()
    dashboard_routes.register()
    app.register_blueprint(dashboard_routes.bp)

    return app


def follow_up_row(row_id=21, day_offset=3, **overrides):
    event_date = (date.today() + timedelta(days=day_offset)).isoformat()
    row = {
        "id": row_id,
        "user_id": 7,
        "event_type": "follow_up",
        "title": "Follow-up check-up with Dr. Aarav Shrestha",
        "category": "Follow-up",
        "event_date": event_date,
        "start_time": "10:00",
        "end_time": "10:30",
        "provider": "Dr. Aarav Shrestha",
        "location": "Patan Hospital, Lalitpur",
        "reminder": "30 minutes before",
        "notes": "Bring your blood pressure log.",
        "status": "Active",
        "created_at": None,
        "snoozed_until": None,
        "dismissed_at": None,
    }
    row.update(overrides)
    return row


class FollowUpTimingTests(unittest.TestCase):
    def test_at_time_reminder_becomes_due_at_the_event_time(self):
        event = {
            "type": FOLLOW_UP_TYPE,
            "date": "2026-12-22",
            "start": "10:00",
            "end": "10:30",
            "reminder": "At time",
            "status": "Active",
        }

        before = reminder_timing(event, datetime(2026, 12, 22, 9, 59))
        due = reminder_timing(event, datetime(2026, 12, 22, 10, 0))
        after_window = reminder_timing(event, datetime(2026, 12, 22, 10, 31))

        self.assertTrue(before["active"])
        self.assertFalse(before["due"])
        self.assertEqual(before["notify_at"], "2026-12-22T10:00:00")
        self.assertTrue(due["active"])
        self.assertTrue(due["due"])
        self.assertFalse(after_window["active"])
        self.assertFalse(after_window["due"])

    def test_reminder_lead_time_moves_the_notification_earlier(self):
        event = {
            "type": FOLLOW_UP_TYPE,
            "date": "2026-12-22",
            "start": "10:00",
            "end": "10:30",
            "reminder": "30 minutes before",
            "status": "Active",
        }

        before = reminder_timing(event, datetime(2026, 12, 22, 9, 29))
        due = reminder_timing(event, datetime(2026, 12, 22, 9, 30))

        self.assertEqual(before["notify_at"], "2026-12-22T09:30:00")
        self.assertFalse(before["due"])
        self.assertTrue(due["due"])

    def test_snooze_overrides_notification_time_until_it_expires(self):
        event = {
            "type": FOLLOW_UP_TYPE,
            "date": "2026-12-22",
            "start": "10:00",
            "end": "10:30",
            "reminder": "At time",
            "status": "Active",
            "snoozed_until": "2026-12-22T10:15:00",
        }

        waiting = reminder_timing(event, datetime(2026, 12, 22, 10, 5))
        due = reminder_timing(event, datetime(2026, 12, 22, 10, 16))

        self.assertTrue(waiting["active"])
        self.assertFalse(waiting["due"])
        self.assertTrue(waiting["is_snoozed"])
        self.assertEqual(waiting["notify_at"], "2026-12-22T10:15:00")
        self.assertEqual(waiting["snoozed_label"], "10:15 AM")
        self.assertTrue(due["due"])

    def test_dismissed_reminders_are_not_active_or_due(self):
        event = {
            "type": FOLLOW_UP_TYPE,
            "date": "2026-12-22",
            "start": "10:00",
            "end": "10:30",
            "reminder": "At time",
            "status": "Dismissed",
        }

        timing = reminder_timing(event, datetime(2026, 12, 22, 10, 5))

        self.assertFalse(timing["active"])
        self.assertFalse(timing["due"])

    def test_clock_format_accepts_plain_times_and_datetimes(self):
        self.assertEqual(format_clock("10:00"), "10:00 AM")
        self.assertEqual(format_clock("2026-12-22T14:05:00"), "2:05 PM")
        self.assertEqual(format_clock(""), "")


class FollowUpModelTests(unittest.TestCase):
    def test_follow_up_queries_are_scoped_to_user_and_event_type(self):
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

        snoozed_until = datetime(2026, 12, 22, 10, 15)
        dismissed_at = datetime(2026, 12, 22, 10, 20)
        with patch("app.models.calendar_model.Database", return_value=FakeDatabase()):
            model = CalendarModel()
            model.follow_up_reminders_for_user(42)
            model.snooze_event(5, 42, snoozed_until)
            model.dismiss_event(5, 42, dismissed_at)

        follow_query, follow_params = calls[0]
        self.assertIn("WHERE user_id = %s AND event_type = %s", follow_query)
        self.assertEqual(follow_params, (42, "follow_up"))

        updates = [call for call in calls if call[0].lstrip().startswith("UPDATE")]
        self.assertEqual(len(updates), 2)
        self.assertIn("SET snoozed_until = %s", updates[0][0])
        self.assertIn("status = 'Active'", updates[0][0])
        self.assertEqual(updates[0][1][0], snoozed_until)
        self.assertEqual(updates[0][1][-3:], (5, 42, "follow_up"))
        self.assertIn("SET status = 'Dismissed'", updates[1][0])
        self.assertEqual(updates[1][1][0], dismissed_at)
        self.assertEqual(updates[1][1][-3:], (5, 42, "follow_up"))

        scoped_selects = [
            call
            for call in calls
            if call[0].lstrip().startswith("SELECT id FROM calendar_events")
        ]
        self.assertEqual(len(scoped_selects), 2)
        for _, params in scoped_selects:
            self.assertEqual(params, (5, 42, "follow_up"))


class FollowUpApiTests(unittest.TestCase):
    def setUp(self):
        self.app = create_follow_up_app()
        self.client = self.app.test_client()

    def _login(self, user_id=7):
        with self.client.session_transaction() as session:
            session["user_id"] = user_id
            session["user_name"] = "Asha Rai"

    def test_reminder_endpoints_require_login(self):
        for method, path, payload in (
            ("get", "/api/calendar/reminders/active", None),
            (
                "post",
                "/api/calendar/reminders/21/snooze",
                {"minutes": 10},
            ),
            ("post", "/api/calendar/reminders/21/dismiss", {}),
        ):
            with self.subTest(method=method, path=path):
                response = getattr(self.client, method)(path, json=payload)
                self.assertEqual(response.status_code, 401)

    @patch("app.controllers.calendar_controller.CalendarModel.create_event")
    def test_create_follow_up_requires_doctor_details(self, create_event):
        self._login()
        response = self.client.post(
            "/api/calendar/events",
            json={
                "type": "follow_up",
                "title": "Follow-up check-up",
                "date": "2099-05-20",
                "start": "10:00",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("doctor", response.get_json()["error"].lower())
        create_event.assert_not_called()

    @patch("app.controllers.calendar_controller.CalendarModel.create_event")
    def test_create_follow_up_saves_date_time_doctor_and_reminder_timing(
        self, create_event
    ):
        self._login()
        calls = []

        def fake_create(user_id, data):
            calls.append((user_id, data))
            return follow_up_row(
                row_id=31,
                event_date=data["date"],
                start_time=data["start"],
                end_time=data["end"] or None,
                category=data["category"],
                reminder=data["reminder"],
                provider=data["provider"],
                location=data["location"],
                title=data["title"],
                notes=data["notes"],
                status=data["status"],
            )

        create_event.side_effect = fake_create
        response = self.client.post(
            "/api/calendar/events",
            json={
                "type": "follow_up",
                "title": "Follow-up check-up",
                "date": "2099-05-20",
                "start": "10:00",
                "provider": "Dr. Aarav Shrestha",
                "location": "Patan Hospital",
                "reminder": "30 minutes before",
            },
        )

        self.assertEqual(response.status_code, 201)
        event = response.get_json()["event"]
        self.assertEqual(event["type"], "follow_up")
        self.assertEqual(event["category"], "Follow-up")
        self.assertEqual(event["status"], "Active")
        self.assertEqual(event["date"], "2099-05-20")
        self.assertEqual(event["start"], "10:00")
        self.assertEqual(event["provider"], "Dr. Aarav Shrestha")
        self.assertEqual(event["location"], "Patan Hospital")
        self.assertEqual(event["reminder"], "30 minutes before")
        self.assertEqual(event["notify_at"], "2099-05-20T09:30:00")
        self.assertTrue(event["active"])
        self.assertFalse(event["due"])
        self.assertEqual(calls[0][0], 7)
        self.assertEqual(calls[0][1]["type"], "follow_up")

    @patch("app.controllers.calendar_controller.CalendarModel.create_event")
    def test_create_follow_up_defaults_to_alert_at_the_scheduled_time(
        self, create_event
    ):
        self._login()

        def fake_create(user_id, data):
            return follow_up_row(
                row_id=32,
                event_date=data["date"],
                start_time=data["start"],
                end_time=data["end"] or None,
                category=data["category"],
                reminder=data["reminder"],
                provider=data["provider"],
                location=data["location"],
                title=data["title"],
                notes=data["notes"],
                status=data["status"],
            )

        create_event.side_effect = fake_create
        response = self.client.post(
            "/api/calendar/events",
            json={
                "type": "follow_up",
                "title": "Eye check-up follow-up",
                "date": "2099-06-01",
                "start": "10:00",
                "provider": "Dr. Nisha Karki",
            },
        )

        self.assertEqual(response.status_code, 201)
        event = response.get_json()["event"]
        self.assertEqual(event["reminder"], "At time")
        self.assertEqual(event["category"], "Follow-up")
        self.assertEqual(event["notify_at"], "2099-06-01T10:00:00")

    @patch(
        "app.controllers.calendar_controller.CalendarModel."
        "follow_up_reminders_for_user"
    )
    def test_active_reminders_only_returns_active_follow_ups(self, fetch_reminders):
        self._login()
        active = follow_up_row(row_id=21, day_offset=3, title="Active follow-up")
        dismissed = follow_up_row(
            row_id=22,
            day_offset=3,
            status="Dismissed",
            title="Dismissed follow-up",
        )
        past = follow_up_row(row_id=23, day_offset=-1, title="Past follow-up")
        fetch_reminders.return_value = [active, dismissed, past]

        response = self.client.get("/api/calendar/reminders/active")

        self.assertEqual(response.status_code, 200)
        fetch_reminders.assert_called_once_with(7)
        payload = response.get_json()
        self.assertIn("now", payload)
        reminders = payload["reminders"]
        self.assertEqual(len(reminders), 1)
        self.assertEqual(reminders[0]["record_id"], 21)
        self.assertEqual(reminders[0]["type"], "follow_up")
        self.assertEqual(reminders[0]["provider"], "Dr. Aarav Shrestha")
        self.assertTrue(reminders[0]["active"])
        self.assertFalse(reminders[0]["due"])
        self.assertIn("notify_at", reminders[0])

    @patch("app.controllers.calendar_controller.CalendarModel.snooze_event")
    @patch("app.controllers.calendar_controller.CalendarModel.find_for_user")
    def test_snooze_reminder_sets_a_new_notification_time(
        self, find_for_user, snooze_event
    ):
        self._login()
        row = follow_up_row(row_id=21, day_offset=3)
        find_for_user.return_value = row
        calls = []

        def fake_snooze(event_id, user_id, snoozed_until):
            calls.append((event_id, user_id, snoozed_until))
            return {**row, "snoozed_until": snoozed_until}

        snooze_event.side_effect = fake_snooze
        response = self.client.post(
            "/api/calendar/reminders/21/snooze", json={"minutes": 15}
        )

        self.assertEqual(response.status_code, 200)
        find_for_user.assert_called_once_with(21, 7)
        self.assertEqual(len(calls), 1)
        event_id, user_id, snoozed_until = calls[0]
        self.assertEqual((event_id, user_id), (21, 7))
        target_day = date.today() + timedelta(days=3)
        expected = datetime(
            target_day.year, target_day.month, target_day.day, 9, 45
        )
        self.assertEqual(snoozed_until, expected)

        reminder = response.get_json()["reminder"]
        self.assertEqual(
            reminder["snoozed_until"],
            f"{target_day.isoformat()}T09:45:00",
        )
        self.assertEqual(reminder["notify_at"], reminder["snoozed_until"])
        self.assertTrue(reminder["is_snoozed"])
        self.assertTrue(reminder["active"])
        self.assertFalse(reminder["due"])
        self.assertIn("9:45 AM", reminder["snoozed_label"])

    @patch("app.controllers.calendar_controller.CalendarModel.snooze_event")
    @patch("app.controllers.calendar_controller.CalendarModel.find_for_user")
    def test_snooze_rejects_unsupported_minutes(
        self, find_for_user, snooze_event
    ):
        self._login()

        response = self.client.post(
            "/api/calendar/reminders/21/snooze", json={"minutes": 7}
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("5, 10, 15, 30, or 60", response.get_json()["error"])
        find_for_user.assert_not_called()
        snooze_event.assert_not_called()

    @patch("app.controllers.calendar_controller.CalendarModel.snooze_event")
    @patch("app.controllers.calendar_controller.CalendarModel.find_for_user")
    def test_snooze_rejects_dismissed_reminders(
        self, find_for_user, snooze_event
    ):
        self._login()
        find_for_user.return_value = follow_up_row(
            row_id=21, day_offset=3, status="Dismissed"
        )

        response = self.client.post(
            "/api/calendar/reminders/21/snooze", json={"minutes": 10}
        )

        self.assertEqual(response.status_code, 409)
        snooze_event.assert_not_called()

    @patch("app.controllers.calendar_controller.CalendarModel.snooze_event")
    @patch("app.controllers.calendar_controller.CalendarModel.find_for_user")
    def test_reminder_actions_ignore_other_event_types(
        self, find_for_user, snooze_event
    ):
        self._login()
        find_for_user.return_value = {
            **follow_up_row(row_id=21),
            "event_type": "reminder",
        }

        response = self.client.post(
            "/api/calendar/reminders/21/snooze", json={"minutes": 10}
        )

        self.assertEqual(response.status_code, 404)
        snooze_event.assert_not_called()

    @patch("app.controllers.calendar_controller.CalendarModel.dismiss_event")
    @patch("app.controllers.calendar_controller.CalendarModel.find_for_user")
    def test_dismiss_reminder_marks_it_dismissed(
        self, find_for_user, dismiss_event
    ):
        self._login()
        row = follow_up_row(row_id=21, day_offset=3)
        find_for_user.return_value = row
        calls = []

        def fake_dismiss(event_id, user_id, dismissed_at):
            calls.append((event_id, user_id, dismissed_at))
            return {
                **row,
                "status": "Dismissed",
                "dismissed_at": dismissed_at,
                "snoozed_until": None,
            }

        dismiss_event.side_effect = fake_dismiss
        response = self.client.post("/api/calendar/reminders/21/dismiss", json={})

        self.assertEqual(response.status_code, 200)
        find_for_user.assert_called_once_with(21, 7)
        self.assertEqual(calls[0][:2], (21, 7))
        self.assertIsInstance(calls[0][2], datetime)
        reminder = response.get_json()["reminder"]
        self.assertEqual(reminder["status"], "Dismissed")
        self.assertFalse(reminder["active"])
        self.assertFalse(reminder["due"])
        self.assertTrue(reminder["dismissed_at"])


class FollowUpPageTests(unittest.TestCase):
    def setUp(self):
        self.app = create_follow_up_app()
        self.client = self.app.test_client()

    def _login(self, user_id=7):
        with self.client.session_transaction() as session:
            session["user_id"] = user_id
            session["user_name"] = "Asha Rai"

    def _dashboard_patches(self, follow_up_rows=None, follow_up_error=None):
        return (
            patch(
                "app.controllers.dashboard_controller.VaultModel.records_for_user",
                return_value=[],
            ),
            patch(
                "app.controllers.dashboard_controller."
                "PrescriptionModel.active_for_user",
                return_value=[],
            ),
            patch(
                "app.controllers.dashboard_controller."
                "DoctorModel.appointments_for",
                return_value=[],
            ),
            patch(
                "app.controllers.calendar_controller.CalendarModel."
                "follow_up_reminders_for_user",
                return_value=follow_up_rows or [],
                side_effect=follow_up_error,
            ),
        )

    def test_smart_reminders_page_shows_only_follow_up_details(self):
        self._login()
        row = follow_up_row(row_id=21, day_offset=3)
        expected_date = (date.today() + timedelta(days=3)).strftime("%d %b %Y")
        with patch(
            "app.controllers.calendar_controller.CalendarModel."
            "follow_up_reminders_for_user",
            return_value=[row],
        ) as follow_up_query:
            response = self.client.get("/calendar?view=follow-up")

        self.assertEqual(response.status_code, 200)
        follow_up_query.assert_called_once_with(7)
        html = response.get_data(as_text=True)
        for marker in (
            "Follow-up Reminders",
            "Date and time",
            "What",
            "Where",
            "How",
            expected_date,
            "10:00 AM – 10:30 AM",
            "Follow-up check-up with Dr. Aarav Shrestha",
            "Dr. Aarav Shrestha",
            "Patan Hospital, Lalitpur",
            "Bring your blood pressure log.",
            "data-followup-item",
            'data-reminder-id="21"',
            'data-edit-followup="21"',
            "data-open-followup-form",
            'id="formModal"',
            'id="eventForm"',
            'id="eventProvider"',
            'id="eventLocation"',
            'id="eventNotes"',
            'id="saveEventBtn"',
            'id="followUpPageToast"',
            "followup-active-tab",
            'href="/calendar?view=follow-up"',
            "window.INITIAL_FOLLOW_UP_REMINDERS",
            "window.CSRF_TOKEN",
            "js/follow-up-page.js",
            'class="menu-link active" aria-current="page"',
            "css/follow-up-reminders.css",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, html)
        self.assertNotIn("id=\"calendarView\"", html)
        self.assertNotIn("No follow-up", html)
        self.assertNotIn("data-followup-empty", html)
        self.assertRegex(
            html,
            r"<button\b[^>]*data-open-followup-form[^>]*>[\s\S]*?Add follow-up",
        )
        self.assertNotRegex(
            html,
            r"<a\b[^>]*href=\"/calendar\?add=follow-up\"[^>]*>[\s\S]*?Add follow-up",
        )
        self.assertRegex(
            html,
            r'<a href="/calendar" class="btn-outline-sm">[\s\S]*?Open calendar'
            r'[\s\S]*?</a>\s*<a\s+href="/calendar\?view=follow-up"\s+'
            r'class="btn-outline-sm followup-active-tab"\s+aria-current="page"\s*>'
            r'[\s\S]*?<span>Follow-up</span>[\s\S]*?</a>\s*'
            r'<button\b[^>]*data-open-followup-form[^>]*>[\s\S]*?Add follow-up',
        )

    def test_smart_reminders_page_shows_no_follow_up_when_empty(self):
        self._login()
        with patch(
            "app.controllers.calendar_controller.CalendarModel."
            "follow_up_reminders_for_user",
            return_value=[],
        ):
            response = self.client.get("/calendar?view=follow-up")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("No follow-up", html)
        self.assertIn("data-followup-empty", html)
        self.assertNotIn("data-followup-item", html)
        for marker in (
            "data-open-followup-form",
            'id="formModal"',
            'id="eventForm"',
            "Add to calendar",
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
            "window.INITIAL_FOLLOW_UP_REMINDERS = []",
            "js/follow-up-page.js",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, html)
        self.assertNotRegex(
            html,
            r"<a\b[^>]*href=\"/calendar\?add=follow-up\"[^>]*>[\s\S]*?Add follow-up",
        )

    def test_smart_reminders_page_uses_fallback_for_missing_details(self):
        self._login()
        row = follow_up_row(location="", notes="")
        with patch(
            "app.controllers.calendar_controller.CalendarModel."
            "follow_up_reminders_for_user",
            return_value=[row],
        ):
            response = self.client.get("/calendar?view=follow-up")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertGreaterEqual(html.count("Not specified"), 2)

    def test_homepage_smart_reminders_card_links_to_follow_up_view(self):
        template = (ROOT / "app" / "templates" / "homepage.html").read_text(
            encoding="utf-8"
        )

        self.assertIn(
            'href="{{ url_for(\'calendar.index\', view=\'follow-up\') }}" '
            'class="feature-card"',
            template,
        )
        self.assertRegex(
            template,
            r"<a href=\"\{\{ url_for\('calendar\.index', view='follow-up'\) \}\}\" "
            r"class=\"feature-card\">(?:(?!</a>)[\s\S])*Smart Reminders",
        )

    def test_calendar_page_offers_follow_up_creation_and_actions(self):
        self._login()
        with patch(
            "app.controllers.calendar_controller.DoctorModel.appointments_for",
            return_value=[],
        ), patch(
            "app.controllers.calendar_controller.CalendarModel.events_for_user",
            return_value=[follow_up_row(row_id=21, day_offset=3)],
        ):
            response = self.client.get("/calendar")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        for marker in (
            'id="addFollowUpBtn"',
            'href="/calendar?view=follow-up"',
            "<span>Follow-up</span>",
            "<span>Add event</span>",
            '<option value="follow_up">Follow-up reminder</option>',
            'id="eventProviderRequired"',
            'id="eventFollowUpHint"',
            "Follow-up alerts",
            "data-reminder-permission",
            'id="reminderAlertStack"',
            "js/follow-up-reminders.js",
            "css/reminders.css",
            'name="csrf-token"',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, html)
        self.assertRegex(
            html,
            r'<a href="/calendar\?view=follow-up" class="btn-outline-sm" '
            r'id="addFollowUpBtn">[\s\S]*?<span>Follow-up</span>',
        )
        self.assertRegex(html, r'"type":\s*"follow_up"')
        self.assertIn("Follow-up check-up with Dr. Aarav Shrestha", html)
        self.assertIn("Dr. Aarav Shrestha", html)
        self.assertRegex(html, r'"notify_at":\s*"')

    def test_dashboard_lists_active_follow_ups_with_dismiss_and_snooze(self):
        self._login()
        active = follow_up_row(row_id=21, day_offset=3)
        dismissed = follow_up_row(
            row_id=22,
            day_offset=3,
            status="Dismissed",
            title="Dismissed follow-up",
        )
        past = follow_up_row(
            row_id=23, day_offset=-1, title="Past follow-up"
        )
        patches = self._dashboard_patches([active, dismissed, past])
        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)

        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('id="activeFollowUpReminders"', html)
        self.assertIn("Active Follow-up Reminders", html)
        self.assertIn("Follow-up check-up with Dr. Aarav Shrestha", html)
        self.assertIn("Dr. Aarav Shrestha", html)
        self.assertIn("Patan Hospital, Lalitpur", html)
        self.assertIn("10:00 AM", html)
        self.assertIn('data-followup-item data-reminder-id="21"', html)
        self.assertIn('data-reminder-action="snooze"', html)
        self.assertIn('data-reminder-action="dismiss"', html)
        self.assertIn("data-reminder-snooze-minutes", html)
        self.assertIn("data-reminder-permission", html)
        self.assertIn('href="/calendar?add=follow-up"', html)
        self.assertIn("js/follow-up-reminders.js", html)
        self.assertIn("<span data-followup-count>1</span> active", html)
        self.assertNotIn("Dismissed follow-up", html)
        self.assertNotIn("Past follow-up", html)
        self.assertIn("Today's Reminders", html)

    def test_dashboard_keeps_working_when_follow_ups_cannot_be_loaded(self):
        self._login()
        patches = self._dashboard_patches(
            follow_up_error=RuntimeError("calendar unavailable")
        )
        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)

        with self.assertLogs(self.app.logger, level="WARNING"):
            response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('id="activeFollowUpReminders"', html)
        self.assertIn("data-followup-empty", html)
        self.assertIn("No active follow-up reminders.", html)


class FollowUpAssetTests(unittest.TestCase):
    def setUp(self):
        self.calendar_script = (
            ROOT / "app" / "static" / "js" / "calendar.js"
        ).read_text(encoding="utf-8")
        self.reminder_script = (
            ROOT / "app" / "static" / "js" / "follow-up-reminders.js"
        ).read_text(encoding="utf-8")
        self.follow_up_page_script = (
            ROOT / "app" / "static" / "js" / "follow-up-page.js"
        ).read_text(encoding="utf-8")
        self.follow_up_page_styles = (
            ROOT / "app" / "static" / "css" / "follow-up-reminders.css"
        ).read_text(encoding="utf-8")
        self.follow_up_form_modal = (
            ROOT / "app" / "templates" / "partials" / "follow_up_form_modal.html"
        ).read_text(encoding="utf-8")
        self.reminder_styles = (
            ROOT / "app" / "static" / "css" / "reminders.css"
        ).read_text(encoding="utf-8")
        self.calendar_styles = (
            ROOT / "app" / "static" / "css" / "calendar.css"
        ).read_text(encoding="utf-8")
        self.dashboard_styles = (
            ROOT / "app" / "static" / "css" / "dashboard.css"
        ).read_text(encoding="utf-8")

    def test_calendar_script_creates_and_manages_follow_up_reminders(self):
        for marker in (
            '"follow_up"',
            "FOLLOW_UP_CATEGORIES",
            "addEventBtn",
            'els.addEventBtn.addEventListener("click", () => fillForm(null))',
            "data-add-followup-date",
            "Add follow-up on this day",
            "data-back-to-calendar",
            "Back to calendar",
            "openFormForDate",
            "syncTypeFields",
            "eventProviderRequired",
            'data-detail-action="snooze"',
            'data-detail-action="dismiss"',
            "/api/calendar/reminders/",
            "medilink:reminder-updated",
            "MediLinkReminders",
            "URLSearchParams",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.calendar_script)

    def test_shared_script_schedules_notifications_and_handles_actions(self):
        for marker in (
            '"/api/calendar/reminders/active"',
            '"Notification" in window',
            "requestPermission",
            "window.setTimeout",
            "REFRESH_INTERVAL = 30000",
            "notify_at",
            "X-CSRFToken",
            "medilink:reminder-updated",
            "reminderAlertStack",
            "data-followup-item",
            "data-reminder-action",
            "data-enable-notifications",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.reminder_script)

    def test_notification_styles_cover_alerts_permission_and_reduced_motion(self):
        for marker in (
            ".reminder-alert-stack",
            ".reminder-alert-card",
            ".reminder-permission-note",
            ".reminder-toast",
            "@media (prefers-reduced-motion: reduce)",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.reminder_styles)

    def test_calendar_and_dashboard_styles_cover_follow_up_ui(self):
        for marker in (
            ".cal-reminder-card",
            ".cal-legend-dot--followup",
            ".cal-field-hint",
            ".detail-reminder-actions",
            ".day-back-btn",
        ):
            with self.subTest(stylesheet="calendar.css", marker=marker):
                self.assertIn(marker, self.calendar_styles)
        for marker in (
            ".followup-card [hidden]",
            ".followup-actions",
            ".followup-snooze-select",
            ".followup-item",
        ):
            with self.subTest(stylesheet="dashboard.css", marker=marker):
                self.assertIn(marker, self.dashboard_styles)

    def test_shared_portal_shell_loads_reminder_assets(self):
        base = (ROOT / "app" / "templates" / "base.html").read_text(
            encoding="utf-8"
        )
        alerts = (
            ROOT / "app" / "templates" / "partials" / "reminder_alerts.html"
        ).read_text(encoding="utf-8")

        self.assertIn("css/reminders.css", base)
        self.assertIn('name="csrf-token"', base)
        self.assertIn("partials/reminder_alerts.html", base)
        self.assertIn("js/follow-up-reminders.js", base)
        self.assertIn('id="reminderAlertStack"', alerts)
        self.assertIn('id="reminderActionToast"', alerts)

    def test_follow_up_page_script_adds_and_updates_through_calendar_api(self):
        for marker in (
            'const EVENTS_ENDPOINT = "/api/calendar/events"',
            "data-open-followup-form",
            "data-edit-followup",
            "INITIAL_FOLLOW_UP_REMINDERS",
            "CSRF_TOKEN",
            "X-CSRFToken",
            'method: "POST"',
            'method: "PUT"',
            'type: "follow_up"',
            "result.event",
            "MediLinkReminders",
            "renderList",
            "emptyStateHtml",
            "showToast",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.follow_up_page_script)

    def test_shared_follow_up_form_modal_matches_calendar_fields(self):
        calendar = (ROOT / "app" / "templates" / "calendar.html").read_text(
            encoding="utf-8"
        )
        for marker in (
            "partials/follow_up_form_modal.html",
        ):
            self.assertIn(marker, calendar)
        for marker in (
            'id="formModal"',
            'id="eventForm"',
            'id="formModalEyebrow"',
            'id="formModalTitle"',
            'id="formError"',
            'id="eventType"',
            'id="eventCategory"',
            'id="eventTitle"',
            'id="eventDate"',
            'id="eventReminder"',
            'id="eventStart"',
            'id="eventEnd"',
            'id="eventProvider"',
            'id="eventProviderLabel"',
            'id="eventProviderRequired"',
            'id="eventLocation"',
            'id="eventLocationLabel"',
            'id="eventFollowUpHint"',
            'id="eventNotes"',
            'id="saveEventBtn"',
            'data-close-modal',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.follow_up_form_modal)

    def test_follow_up_page_styles_cover_inline_form_edit_and_empty_state(self):
        for marker in (
            "--cal-border",
            ".followup-edit-btn",
            ".followup-active-tab",
            ".followup-empty-state",
            ".followup-reminder-details",
            "@media (max-width: 640px)",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.follow_up_page_styles)


if __name__ == "__main__":
    unittest.main()
