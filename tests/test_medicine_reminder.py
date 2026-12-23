import re
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from app.extensions import csrf, limiter
from app.models.medicine_reminder_model import MedicineReminderModel
from app.routes.medicine_reminder_routes import MedicineReminderRoutes


ROOT = Path(__file__).resolve().parents[1]

INITIAL_REMINDER_ROWS = [
    {
        "id": 1,
        "user_id": 1,
        "medicine_name": "Metformin",
        "dosage": "500 mg",
        "reminder_time": timedelta(hours=8),
        "instruction": "After breakfast",
        "status": "pending",
    },
    {
        "id": 2,
        "user_id": 1,
        "medicine_name": "Amlodipine",
        "dosage": "5 mg",
        "reminder_time": timedelta(hours=9),
        "instruction": "After breakfast",
        "status": "taken",
    },
    {
        "id": 3,
        "user_id": 1,
        "medicine_name": "Metformin",
        "dosage": "500 mg",
        "reminder_time": timedelta(hours=13, minutes=30),
        "instruction": "After lunch",
        "status": "pending",
    },
    {
        "id": 4,
        "user_id": 1,
        "medicine_name": "Atorvastatin",
        "dosage": "10 mg",
        "reminder_time": timedelta(hours=21),
        "instruction": "Before bed",
        "status": "pending",
    },
]

INITIAL_HISTORY_ROWS = [
    {
        "id": 7,
        "user_id": 1,
        "reminder_id": 2,
        "medicine_name": "Amlodipine",
        "dosage": "5 mg",
        "scheduled_time": timedelta(hours=9),
        "instruction": "After breakfast",
        "action": "taken",
        "scheduled_date": date(2026, 12, 22),
        "logged_at": datetime(2026, 12, 22, 9, 5, 0),
    }
]


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)

    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)

    return bp


def create_medicine_reminder_app(csrf_enabled=False):
    app = Flask(
        "medilink-medicine-reminder-tests",
        template_folder=str(ROOT / "app" / "templates"),
        static_folder=str(ROOT / "app" / "static"),
    )
    app.secret_key = "test-secret"
    app.config["WTF_CSRF_ENABLED"] = csrf_enabled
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
        _stub_blueprint("dashboard", [("/dashboard", "dashboard", "dashboard")])
    )
    app.register_blueprint(
        _stub_blueprint("calendar", [("/calendar", "index", "calendar")])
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
        _stub_blueprint(
            "prescription_records",
            [("/prescriptions", "dashboard", "prescriptions")],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "prescriptions",
            [("/prescription-checker", "checker", "prescription-checker")],
        )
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
        _stub_blueprint("profile", [("/profile", "profile", "profile")])
    )
    app.register_blueprint(_stub_blueprint("vault", [("/vault", "vault", "vault")]))
    app.register_blueprint(
        _stub_blueprint("feedback", [("/feedback", "index", "feedback")])
    )

    routes = MedicineReminderRoutes()
    routes.register()
    app.register_blueprint(routes.bp)

    return app, routes.controller


class MedicineReminderTestBase(unittest.TestCase):
    def setUp(self):
        self.app, self.controller = create_medicine_reminder_app()
        self.client = self.app.test_client()
        self.list_calls = []
        self.create_calls = []
        self.action_calls = []
        self.delete_calls = []
        self.reset_calls = []
        self.reminders = [dict(row) for row in INITIAL_REMINDER_ROWS]
        self.history = [dict(row) for row in INITIAL_HISTORY_ROWS]
        self.set_action_result = True
        self.delete_result = True

        model = self.controller.reminder_model
        model.list_for_user = self._fake_list
        model.history_for_user = self._fake_history
        model.create = self._fake_create
        model.set_action = self._fake_set_action
        model.delete_for_user = self._fake_delete
        model.reset_for_user = self._fake_reset

    def _fake_list(self, user_id, today=None):
        self.list_calls.append((user_id, today))
        return [dict(row) for row in self.reminders]

    def _fake_history(self, user_id, limit=200):
        return [dict(row) for row in self.history]

    def _fake_create(self, user_id, medicine_name, dosage, reminder_time, instruction):
        self.create_calls.append(
            (user_id, medicine_name, dosage, reminder_time, instruction)
        )
        return 99

    def _fake_set_action(self, user_id, reminder_id, action, today=None):
        self.action_calls.append((user_id, reminder_id, action))
        return self.set_action_result

    def _fake_delete(self, user_id, reminder_id):
        self.delete_calls.append((user_id, reminder_id))
        return self.delete_result

    def _fake_reset(self, user_id, sample_reminders):
        self.reset_calls.append((user_id, list(sample_reminders)))
        return True

    def login_as(self, client=None):
        target = client or self.client
        with target.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"


class MedicineReminderPageTests(MedicineReminderTestBase):
    def test_anonymous_visitor_is_sent_to_login(self):
        response = self.client.get("/medicine-reminder")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/login"))

    def test_page_loads_user_reminders_and_history_from_the_database(self):
        self.login_as()
        response = self.client.get("/medicine-reminder")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.list_calls[0][0], 1)
        html = response.get_data(as_text=True)
        self.assertIn("window.INITIAL_MEDICINE_REMINDERS", html)
        self.assertIn("window.INITIAL_MEDICINE_HISTORY", html)
        self.assertIn("Metformin", html)
        self.assertIn("Amlodipine", html)
        self.assertIn("Atorvastatin", html)
        self.assertIn("recorded_at", html)

    def test_demo_page_renders_inside_the_shared_portal_shell(self):
        self.login_as()
        response = self.client.get("/medicine-reminder")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('class="portal-shell"', html)
        self.assertIn('id="portalMenu"', html)
        self.assertIn("js/portal-menu.js", html)
        self.assertIn(
            'href="/medicine-reminder" class="menu-link active" aria-current="page"',
            html,
        )
        self.assertEqual(html.count('aria-current="page"'), 1)

    def test_demo_content_is_explicitly_labelled_and_database_backed(self):
        self.login_as()
        html = self.client.get("/medicine-reminder").get_data(as_text=True)

        self.assertIn("Demo only", html)
        self.assertIn("MediLink demo account in the database", html)
        self.assertIn("does not run a server notification service", html)
        self.assertIn("Optional browser notifications are demo-only", html)
        self.assertIn('role="note"', html)
        self.assertNotIn("localStorage", html.split("<body", 1)[1])
        self.assertNotIn("saved only in this browser", html)
        self.assertIn("Medicine Reminder", html)

    def test_sample_medicines_and_controls_are_present(self):
        self.login_as()
        html = self.client.get("/medicine-reminder").get_data(as_text=True)

        for medicine in ("Metformin", "Amlodipine", "Atorvastatin"):
            with self.subTest(medicine=medicine):
                self.assertIn(medicine, html)

        for element_id in (
            "reminderTotal",
            "reminderTaken",
            "reminderPending",
            "reminderAdherence",
            "reminderList",
            "reminderListStatus",
            "medicineReminderForm",
            "medicineName",
            "medicineDose",
            "medicineTime",
            "medicineInstruction",
            "reminderFormStatus",
            "enableNotificationsBtn",
            "testNotificationBtn",
            "notificationStatus",
            "reminderHistoryList",
            "historyTotal",
            "historyTaken",
            "historySkipped",
            "historyAdherence",
            "reminderHistoryStatus",
            "resetDemoBtn",
        ):
            with self.subTest(element_id=element_id):
                self.assertIn('id="' + element_id + '"', html)

        self.assertIn("window.CSRF_TOKEN", html)
        self.assertIn("css/medicine-reminder.css", html)
        self.assertIn("js/medicine-reminder.js", html)


class MedicineReminderApiTests(MedicineReminderTestBase):
    def test_api_requires_login(self):
        endpoints = [
            ("get", "/api/medicine-reminders", None),
            (
                "post",
                "/api/medicine-reminders",
                {"medicine": "Aspirin", "dose": "75 mg", "time": "08:00"},
            ),
            ("post", "/api/medicine-reminders/1/status", {"action": "taken"}),
            ("delete", "/api/medicine-reminders/1", None),
            ("post", "/api/medicine-reminders/reset", {}),
        ]
        for method, url, payload in endpoints:
            with self.subTest(method=method, url=url):
                response = getattr(self.client, method)(url, json=payload)
                self.assertEqual(response.status_code, 401)
                self.assertIn("error", response.get_json())

    def test_api_list_returns_formatted_state_for_logged_in_user(self):
        self.login_as()
        response = self.client.get("/api/medicine-reminders")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.list_calls[0][0], 1)
        data = response.get_json()
        self.assertEqual(data["date"], date.today().isoformat())
        self.assertEqual(data["reminders"][0]["time"], "08:00")
        self.assertEqual(data["reminders"][1]["status"], "taken")
        self.assertEqual(data["history"][0]["scheduled_time"], "09:00")
        self.assertEqual(data["history"][0]["recorded_at"], "2026-12-22T09:05:00")
        self.assertEqual(data["history"][0]["reminder_id"], 2)

    def test_api_create_validates_input(self):
        self.login_as()
        invalid_payloads = [
            {},
            {"medicine": "", "dose": "500 mg", "time": "08:00"},
            {"medicine": "Metformin", "dose": "", "time": "08:00"},
            {"medicine": "Metformin", "dose": "500 mg", "time": "25:00"},
            {"medicine": "x" * 151, "dose": "500 mg", "time": "08:00"},
            {"medicine": "Metformin", "dose": "x" * 81, "time": "08:00"},
            {
                "medicine": "Metformin",
                "dose": "500 mg",
                "time": "08:00",
                "instruction": "x" * 121,
            },
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                response = self.client.post(
                    "/api/medicine-reminders", json=payload
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.get_json())

        self.assertEqual(self.create_calls, [])

    def test_api_create_saves_reminder_and_returns_state(self):
        self.login_as()
        response = self.client.post(
            "/api/medicine-reminders",
            json={
                "medicine": "  Paracetamol  ",
                "dose": " 500 mg ",
                "time": "08:30",
                "instruction": "  After food ",
            },
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            self.create_calls,
            [(1, "Paracetamol", "500 mg", "08:30", "After food")],
        )
        data = response.get_json()
        self.assertEqual(data["created_id"], 99)
        self.assertEqual(data["reminders"][0]["medicine"], "Metformin")

    def test_api_create_defaults_instruction_and_enforces_reminder_limit(self):
        self.login_as()
        response = self.client.post(
            "/api/medicine-reminders",
            json={"medicine": "Paracetamol", "dose": "500 mg", "time": "08:30"},
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.create_calls[-1][4], "With food")

        self.reminders = [
            dict(INITIAL_REMINDER_ROWS[0], id=index) for index in range(30)
        ]
        limited = self.client.post(
            "/api/medicine-reminders",
            json={"medicine": "Paracetamol", "dose": "500 mg", "time": "08:30"},
        )
        self.assertEqual(limited.status_code, 400)
        self.assertIn("30", limited.get_json()["error"])
        self.assertEqual(len(self.create_calls), 1)

    def test_api_status_updates_taken_skipped_and_undo(self):
        self.login_as()
        for action in ("taken", "skipped", "pending"):
            with self.subTest(action=action):
                response = self.client.post(
                    "/api/medicine-reminders/5/status", json={"action": action}
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(self.action_calls[-1], (1, 5, action))
                self.assertIn("reminders", response.get_json())

    def test_api_status_validates_action_and_ownership(self):
        self.login_as()
        invalid = self.client.post(
            "/api/medicine-reminders/5/status", json={"action": "removed"}
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertIn("error", invalid.get_json())

        self.set_action_result = False
        missing = self.client.post(
            "/api/medicine-reminders/5/status", json={"action": "taken"}
        )
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(self.action_calls[-1], (1, 5, "taken"))

    def test_api_delete_removes_owned_reminder(self):
        self.login_as()
        response = self.client.delete("/api/medicine-reminders/5")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.delete_calls, [(1, 5)])
        self.assertIn("reminders", response.get_json())

        self.delete_result = False
        missing = self.client.delete("/api/medicine-reminders/5")
        self.assertEqual(missing.status_code, 404)
        self.assertIn("error", missing.get_json())

    def test_api_reset_restores_sample_reminders(self):
        self.login_as()
        response = self.client.post("/api/medicine-reminders/reset", json={})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.reset_calls[0][0], 1)
        samples = self.reset_calls[0][1]
        self.assertEqual(len(samples), 4)
        self.assertEqual(
            samples[0],
            {
                "medicine": "Metformin",
                "dose": "500 mg",
                "time": "08:00",
                "instruction": "After breakfast",
            },
        )
        self.assertIn("reminders", response.get_json())


class MedicineReminderCsrfTests(MedicineReminderTestBase):
    def setUp(self):
        self.app, self.controller = create_medicine_reminder_app(csrf_enabled=True)
        self.client = self.app.test_client()
        self.list_calls = []
        self.reset_calls = []
        self.controller.reminder_model.list_for_user = lambda user_id: []
        self.controller.reminder_model.history_for_user = lambda user_id: []
        self.controller.reminder_model.reset_for_user = lambda user_id, samples: (
            self.reset_calls.append((user_id, list(samples))) or True
        )

    def test_api_mutation_without_csrf_token_is_rejected(self):
        self.login_as()
        response = self.client.post("/api/medicine-reminders/reset", json={})

        self.assertEqual(response.status_code, 400)
        self.assertIn("CSRF", response.get_data(as_text=True))
        self.assertEqual(self.reset_calls, [])

    def test_api_mutation_with_csrf_token_is_accepted(self):
        self.login_as()
        page = self.client.get("/medicine-reminder")
        token = re.search(
            r'window\.CSRF_TOKEN = "([^"]+)"', page.get_data(as_text=True)
        ).group(1)
        response = self.client.post(
            "/api/medicine-reminders/reset",
            json={},
            headers={"X-CSRFToken": token},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.reset_calls[0][0], 1)


class FakeDatabase:
    def __init__(self, one_rows=None, all_rows=None, affected=1, lastrowid=77):
        self.one_rows = list(one_rows or [])
        self.all_rows = list(all_rows or [])
        self.affected = affected
        self.lastrowid = lastrowid
        self.calls = []
        self.in_transaction = False
        self.commits = 0
        self.rollbacks = 0
        self.auto_commits = 0

    def fetch_one(self, query, params=None):
        self.calls.append(("fetch_one", query, params))
        if "ROW_COUNT" in query:
            return {"affected": self.affected}
        return self.one_rows.pop(0) if self.one_rows else None

    def fetch_all(self, query, params=None):
        self.calls.append(("fetch_all", query, params))
        return self.all_rows.pop(0) if self.all_rows else []

    def execute(self, query, params=None):
        self.calls.append(("execute", query, params))
        if not self.in_transaction:
            self.auto_commits += 1
        return self.lastrowid

    def transaction(self):
        db = self

        class _Transaction:
            def __enter__(self):
                db.in_transaction = True
                db.calls.append(("transaction_enter", "", None))
                return db

            def __exit__(self, exc_type, exc, tb):
                db.in_transaction = False
                if exc_type is None:
                    db.commits += 1
                else:
                    db.rollbacks += 1
                return False

        return _Transaction()

    def close(self):
        pass


class MedicineReminderModelTests(unittest.TestCase):
    @patch("app.models.medicine_reminder_model.Database")
    def test_list_for_user_scopes_to_user_and_joins_today_status(
        self, database_class
    ):
        db = FakeDatabase(all_rows=[INITIAL_REMINDER_ROWS])
        database_class.return_value = db

        rows = MedicineReminderModel().list_for_user(
            42, today=date(2026, 12, 22)
        )

        query, params = [call for call in db.calls if call[0] == "fetch_all"][0][1:]
        self.assertIn("WHERE r.user_id = %s", query)
        self.assertIn("LEFT JOIN medicine_reminder_logs l", query)
        self.assertIn("l.scheduled_date = %s", query)
        self.assertEqual(params, (date(2026, 12, 22), 42))
        self.assertEqual(len(rows), 4)

    @patch("app.models.medicine_reminder_model.Database")
    def test_history_for_user_scopes_and_orders_newest_first(self, database_class):
        db = FakeDatabase(all_rows=[INITIAL_HISTORY_ROWS])
        database_class.return_value = db

        rows = MedicineReminderModel().history_for_user(42, limit=50)

        query, params = [call for call in db.calls if call[0] == "fetch_all"][0][1:]
        self.assertIn("WHERE user_id = %s", query)
        self.assertIn("ORDER BY logged_at DESC, id DESC", query)
        self.assertEqual(params, (42, 50))
        self.assertEqual(len(rows), 1)

    @patch("app.models.medicine_reminder_model.Database")
    def test_create_inserts_reminder_for_user(self, database_class):
        db = FakeDatabase(lastrowid=23)
        database_class.return_value = db

        new_id = MedicineReminderModel().create(
            1, "Paracetamol", "500 mg", "08:30", "After food"
        )

        self.assertEqual(new_id, 23)
        query, params = [call for call in db.calls if call[0] == "execute"][0][1:]
        self.assertIn("INSERT INTO medicine_reminders", query)
        self.assertEqual(
            params, (1, "Paracetamol", "500 mg", "08:30", "After food")
        )
        self.assertEqual(db.auto_commits, 1)

    @patch("app.models.medicine_reminder_model.Database")
    def test_set_action_marks_taken_atomically_with_snapshot(self, database_class):
        reminder = dict(INITIAL_REMINDER_ROWS[2], user_id=1)
        db = FakeDatabase(one_rows=[reminder])
        database_class.return_value = db

        result = MedicineReminderModel().set_action(
            1, 3, "taken", today=date(2026, 12, 22)
        )

        self.assertTrue(result)
        self.assertEqual(db.commits, 1)
        self.assertEqual(db.auto_commits, 0)
        writes = [
            (query, params)
            for kind, query, params in db.calls
            if kind == "execute"
        ]
        self.assertEqual(len(writes), 1)
        query, params = writes[0]
        self.assertIn("INSERT INTO medicine_reminder_logs", query)
        self.assertIn("ON DUPLICATE KEY UPDATE", query)
        self.assertEqual(
            params,
            (
                1,
                3,
                "Metformin",
                "500 mg",
                "13:30",
                "After lunch",
                "taken",
                date(2026, 12, 22),
            ),
        )

    @patch("app.models.medicine_reminder_model.Database")
    def test_set_action_pending_deletes_todays_log(self, database_class):
        reminder = dict(INITIAL_REMINDER_ROWS[0], user_id=1)
        db = FakeDatabase(one_rows=[reminder])
        database_class.return_value = db

        result = MedicineReminderModel().set_action(
            1, 1, "pending", today=date(2026, 12, 22)
        )

        self.assertTrue(result)
        writes = [
            (query, params)
            for kind, query, params in db.calls
            if kind == "execute"
        ]
        self.assertEqual(len(writes), 1)
        self.assertIn("DELETE FROM medicine_reminder_logs", writes[0][0])
        self.assertEqual(writes[0][1], (1, 1, date(2026, 12, 22)))

    @patch("app.models.medicine_reminder_model.Database")
    def test_set_action_rejects_other_users_reminder(self, database_class):
        db = FakeDatabase(one_rows=[None])
        database_class.return_value = db

        result = MedicineReminderModel().set_action(1, 99, "taken")

        self.assertFalse(result)
        writes = [call for call in db.calls if call[0] == "execute"]
        self.assertEqual(writes, [])
        select_query, select_params = [
            call[1:] for call in db.calls if call[0] == "fetch_one"
        ][0]
        self.assertIn("WHERE id = %s AND user_id = %s", select_query)
        self.assertEqual(select_params, (99, 1))

    @patch("app.models.medicine_reminder_model.Database")
    def test_delete_for_user_scopes_delete_and_reports_affected(self, database_class):
        db = FakeDatabase(affected=1)
        database_class.return_value = db

        result = MedicineReminderModel().delete_for_user(1, 5)

        self.assertTrue(result)
        delete_query, delete_params = [
            call[1:] for call in db.calls if call[0] == "execute"
        ][0]
        self.assertIn("DELETE FROM medicine_reminders", delete_query)
        self.assertIn("WHERE id = %s AND user_id = %s", delete_query)
        self.assertEqual(delete_params, (5, 1))
        self.assertTrue(
            any(call[0] == "fetch_one" and "ROW_COUNT" in call[1] for call in db.calls)
        )

        db = FakeDatabase(affected=0)
        database_class.return_value = db
        self.assertFalse(MedicineReminderModel().delete_for_user(1, 5))

    @patch("app.models.medicine_reminder_model.Database")
    def test_reset_for_user_clears_and_inserts_samples(self, database_class):
        db = FakeDatabase()
        database_class.return_value = db
        samples = [
            {
                "medicine": "Metformin",
                "dose": "500 mg",
                "time": "08:00",
                "instruction": "After breakfast",
            },
            {
                "medicine": "Amlodipine",
                "dose": "5 mg",
                "time": "09:00",
                "instruction": "After breakfast",
            },
        ]

        result = MedicineReminderModel().reset_for_user(1, samples)

        self.assertTrue(result)
        self.assertEqual(db.commits, 1)
        writes = [
            (query, params)
            for kind, query, params in db.calls
            if kind == "execute"
        ]
        self.assertEqual(len(writes), 4)
        self.assertIn("DELETE FROM medicine_reminder_logs", writes[0][0])
        self.assertEqual(writes[0][1], (1,))
        self.assertIn("DELETE FROM medicine_reminders", writes[1][0])
        self.assertEqual(writes[1][1], (1,))
        self.assertIn("INSERT INTO medicine_reminders", writes[2][0])
        self.assertEqual(
            writes[2][1], (1, "Metformin", "500 mg", "08:00", "After breakfast")
        )
        self.assertEqual(
            writes[3][1], (1, "Amlodipine", "5 mg", "09:00", "After breakfast")
        )


class MedicineReminderAssetTests(unittest.TestCase):
    def setUp(self):
        self.script = (
            ROOT / "app" / "static" / "js" / "medicine-reminder.js"
        ).read_text(encoding="utf-8")
        self.styles = (
            ROOT / "app" / "static" / "css" / "medicine-reminder.css"
        ).read_text(encoding="utf-8")

    def test_script_uses_database_api_and_csrf_not_local_storage(self):
        for marker in (
            "window.INITIAL_MEDICINE_REMINDERS",
            "window.INITIAL_MEDICINE_HISTORY",
            "/api/medicine-reminders",
            "fetch(",
            "window.CSRF_TOKEN",
            "X-CSRFToken",
            "apiRequest",
            "applyState",
            "catch (error)",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.script)

        self.assertNotIn("localStorage", self.script)
        self.assertNotIn("MEDICINE_REMINDER_SAMPLES", self.script)
        self.assertNotIn("serviceWorker", self.script)

    def test_script_escapes_user_supplied_text(self):
        self.assertIn("escapeHtml", self.script)
        self.assertIn("MediLink.escapeHtml", self.script)

    def test_script_supports_take_skip_undo_and_reset(self):
        for marker in (
            'action === "take"',
            'action === "skip"',
            'action === "undo"',
            'action === "remove"',
            "resetDemoBtn",
            'data-action="take"',
            'data-action="skip"',
            'action: "taken"',
            'action: "skipped"',
            'action: "pending"',
            "/status",
            "/api/medicine-reminders/reset",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.script)

    def test_script_renders_dated_history_and_adherence(self):
        for marker in (
            "reminderHistoryList",
            "historyTotal",
            "historyTaken",
            "historySkipped",
            "historyAdherence",
            "todayKey()",
            "recorded_at",
            "scheduled_time",
            "Date.parse(b.recorded_at) - Date.parse(a.recorded_at)",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.script)

    def test_script_uses_browser_notifications_only_while_page_is_open(self):
        for marker in (
            '"Notification" in window',
            "Notification.requestPermission",
            "new window.Notification",
            "setInterval(checkDueReminders, 5000)",
            "checkDueReminders",
            "item.time !== currentTime",
            "notifiedKeys",
            "Medicine reminder (Demo)",
            "testNotificationBtn",
            "notificationStatus",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.script)

    def test_styles_are_responsive_and_share_shell_spacing(self):
        self.assertIn(".reminder-shell", self.styles)
        self.assertIn(".reminder-notify-card", self.styles)
        self.assertIn(".reminder-history-card", self.styles)
        self.assertIn(".reminder-history-item", self.styles)
        self.assertIn("@media (max-width: 980px)", self.styles)
        self.assertIn("@media (max-width: 640px)", self.styles)
        self.assertIn("prefers-reduced-motion: reduce", self.styles)


if __name__ == "__main__":
    unittest.main()
