import unittest
from pathlib import Path

from flask import Blueprint, Flask

from app.extensions import csrf, limiter
from app.routes.medicine_reminder_routes import MedicineReminderRoutes


ROOT = Path(__file__).resolve().parents[1]


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)

    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)

    return bp


def create_medicine_reminder_app():
    app = Flask(
        "medilink-medicine-reminder-tests",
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
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint("profile", [("/profile", "profile", "profile")])
    )
    app.register_blueprint(_stub_blueprint("vault", [("/vault", "vault", "vault")]))

    routes = MedicineReminderRoutes()
    routes.register()
    app.register_blueprint(routes.bp)

    return app


class MedicineReminderTests(unittest.TestCase):
    def setUp(self):
        self.app = create_medicine_reminder_app()
        self.client = self.app.test_client()

    def login_as(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

    def test_anonymous_visitor_is_sent_to_login(self):
        response = self.client.get("/medicine-reminder")

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/login"))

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

    def test_demo_content_is_explicitly_labelled_and_sample_only(self):
        self.login_as()
        html = self.client.get("/medicine-reminder").get_data(as_text=True)

        self.assertIn("Demo only", html)
        self.assertIn("does not run a server notification service", html)
        self.assertIn("Optional browser notifications are demo-only", html)
        self.assertIn("saved only in this browser", html)
        self.assertIn('role="note"', html)
        self.assertIn("localStorage", html)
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

        self.assertIn("css/medicine-reminder.css", html)
        self.assertIn("js/medicine-reminder.js", html)


class MedicineReminderAssetTests(unittest.TestCase):
    def setUp(self):
        self.script = (
            ROOT / "app" / "static" / "js" / "medicine-reminder.js"
        ).read_text(encoding="utf-8")
        self.styles = (
            ROOT / "app" / "static" / "css" / "medicine-reminder.css"
        ).read_text(encoding="utf-8")

    def test_script_keeps_demo_state_browser_only(self):
        self.assertIn("medilink.medicineReminder.demo.v1", self.script)
        self.assertIn("medilink.medicineReminder.demo.history.v1", self.script)
        self.assertIn("localStorage.getItem", self.script)
        self.assertIn("localStorage.setItem", self.script)
        self.assertIn("try {", self.script)
        self.assertIn("catch (error)", self.script)
        self.assertNotIn("fetch(", self.script)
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
            'recordHistory(item, "taken")',
            'recordHistory(item, "skipped")',
            "removeTodayHistory(item.id)",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.script)

    def test_script_logs_dated_history_and_adherence(self):
        for marker in (
            "reminderHistoryList",
            "historyTotal",
            "historyTaken",
            "historySkipped",
            "historyAdherence",
            "todayKey()",
            "recordedAt",
            "scheduledTime",
            "Date.parse(b.recordedAt) - Date.parse(a.recordedAt)",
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
