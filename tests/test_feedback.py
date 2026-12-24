import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from app.extensions import csrf
from app.models.feedback_model import FeedbackModel
from app.routes.feedback_routes import FeedbackRoutes


ROOT = Path(__file__).resolve().parents[1]


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)

    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)

    return bp


def create_feedback_app():
    app = Flask(
        "medilink-feedback-tests",
        template_folder=str(ROOT / "app" / "templates"),
        static_folder=str(ROOT / "app" / "static"),
    )
    app.secret_key = "test-secret"
    app.config["WTF_CSRF_ENABLED"] = False
    app.config["RATELIMIT_ENABLED"] = False
    csrf.init_app(app)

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
        _stub_blueprint("calendar", [("/calendar", "index", "calendar")])
    )
    app.register_blueprint(
        _stub_blueprint(
            "medicine_reminder",
            [("/medicine-reminder", "index", "medicine-reminder")],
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
    app.register_blueprint(_stub_blueprint("vault", [("/vault", "vault", "vault")]))
    app.register_blueprint(
        _stub_blueprint(
            "health_history",
            [("/health-history", "index", "health-history")],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "dashboard",
            [("/dashboard", "dashboard", "dashboard")],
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

    feedback_routes = FeedbackRoutes()
    feedback_routes.register()
    app.register_blueprint(feedback_routes.bp)
    return app


class FakeFeedbackDatabase:
    def __init__(self, rows=None, lastrowid=12):
        self.rows = list(rows or [])
        self.lastrowid = lastrowid
        self.calls = []

    def execute(self, query, params=None):
        self.calls.append(("execute", query, params))
        return self.lastrowid

    def fetch_all(self, query, params=None):
        self.calls.append(("fetch_all", query, params))
        return list(self.rows)

    def close(self):
        pass


class FeedbackControllerTests(unittest.TestCase):
    def setUp(self):
        self.app = create_feedback_app()
        self.client = self.app.test_client()

    def _log_in(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

    @patch(
        "app.models.feedback_model.FeedbackModel.recent_for_user",
        return_value=[],
    )
    def test_feedback_requires_login(self, recent_for_user):
        response = self.client.get("/feedback")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])
        recent_for_user.assert_not_called()

    @patch(
        "app.models.feedback_model.FeedbackModel.recent_for_user",
        return_value=[],
    )
    def test_feedback_page_renders_types_and_shared_navigation(
        self, recent_for_user
    ):
        self._log_in()

        response = self.client.get("/feedback")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        recent_for_user.assert_called_once_with(1)
        for text in (
            "Send Feedback",
            'name="feedback_type"',
            'value="problem"',
            'value="suggestion"',
            'value="compliment"',
            "Problem",
            "Suggestion",
            "Compliment",
            'name="message"',
            'id="feedbackMessage"',
            'name="csrf_token"',
            'action="/feedback"',
            "js/feedback.js",
            "css/feedback.css",
            'href="/feedback" class="menu-link active" aria-current="page"',
            'href="/feedback" class="active-footer"',
            "Submit feedback",
        ):
            with self.subTest(text=text):
                self.assertIn(text, html)

    @patch(
        "app.models.feedback_model.FeedbackModel.recent_for_user",
        return_value=[],
    )
    @patch("app.models.feedback_model.FeedbackModel.create", return_value=12)
    def test_submit_feedback_shows_confirmation(self, create, recent_for_user):
        self._log_in()

        response = self.client.post(
            "/feedback",
            data={
                "feedback_type": "problem",
                "message": "  The map freezes when I search.  ",
            },
            follow_redirects=True,
        )

        self.assertEqual(response.status_code, 200)
        create.assert_called_once_with(
            1, "problem", "The map freezes when I search."
        )
        html = response.get_data(as_text=True)
        self.assertIn(
            "Thank you! Your feedback has been submitted successfully.", html
        )
        self.assertIn("flash-success", html)

    @patch(
        "app.models.feedback_model.FeedbackModel.recent_for_user",
        return_value=[],
    )
    @patch("app.models.feedback_model.FeedbackModel.create", return_value=12)
    def test_submit_feedback_accepts_suggestion_and_compliment(
        self, create, recent_for_user
    ):
        self._log_in()
        for feedback_type, message in (
            ("suggestion", "Please add dark mode to the vault."),
            ("compliment", "The doctor search is very helpful."),
        ):
            with self.subTest(feedback_type=feedback_type):
                response = self.client.post(
                    "/feedback",
                    data={"feedback_type": feedback_type, "message": message},
                )
                self.assertEqual(response.status_code, 302)
                self.assertEqual(response.headers["Location"], "/feedback")
        self.assertEqual(create.call_count, 2)

    @patch(
        "app.models.feedback_model.FeedbackModel.recent_for_user",
        return_value=[],
    )
    @patch("app.models.feedback_model.FeedbackModel.create", return_value=12)
    def test_invalid_feedback_returns_errors_without_saving(
        self, create, recent_for_user
    ):
        self._log_in()
        cases = [
            (
                {"feedback_type": "", "message": "Valid feedback message."},
                "Please select a feedback type.",
            ),
            (
                {"feedback_type": "other", "message": "Valid feedback message."},
                "Please select a feedback type.",
            ),
            (
                {"feedback_type": "problem", "message": "  "},
                "Please enter your feedback.",
            ),
            (
                {"feedback_type": "suggestion", "message": "Hey"},
                "Please write at least 5 characters of feedback.",
            ),
            (
                {"feedback_type": "problem", "message": "x" * 2001},
                "Feedback must be 2000 characters or fewer.",
            ),
        ]
        for data, expected_error in cases:
            with self.subTest(data=data):
                response = self.client.post("/feedback", data=data)
                self.assertEqual(response.status_code, 400)
                html = response.get_data(as_text=True)
                self.assertIn(expected_error, html)
        create.assert_not_called()

    @patch(
        "app.models.feedback_model.FeedbackModel.recent_for_user",
        return_value=[
            {
                "id": 4,
                "feedback_type": "suggestion",
                "message": "Add dark mode to the vault.",
                "status": "new",
                "created_at": datetime(2026, 12, 21, 10, 0),
                "display_date": "21 Dec 2026",
            }
        ],
    )
    def test_feedback_page_lists_recent_feedback(self, recent_for_user):
        self._log_in()

        response = self.client.get("/feedback")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("Recent feedback", html)
        self.assertIn("Suggestion", html)
        self.assertIn("Received", html)
        self.assertIn("Add dark mode to the vault.", html)
        self.assertIn("Submitted 21 Dec 2026", html)

    @patch(
        "app.models.feedback_model.FeedbackModel.recent_for_user",
        return_value=[],
    )
    @patch("app.models.feedback_model.FeedbackModel.create", return_value=12)
    def test_invalid_feedback_preserves_entered_message(self, create, recent_for_user):
        self._log_in()
        message = "My detailed feedback without choosing a type."

        response = self.client.post(
            "/feedback",
            data={"feedback_type": "", "message": message},
        )

        self.assertEqual(response.status_code, 400)
        html = response.get_data(as_text=True)
        self.assertIn(message, html)
        create.assert_not_called()


class FeedbackModelTests(unittest.TestCase):
    @patch("app.models.feedback_model.Database")
    def test_create_inserts_feedback_for_user(self, database_class):
        db = FakeFeedbackDatabase()
        database_class.return_value = db

        feedback_id = FeedbackModel().create(7, "problem", "Map search freezes.")

        self.assertEqual(feedback_id, 12)
        kind, query, params = db.calls[0]
        self.assertEqual(kind, "execute")
        self.assertIn("INSERT INTO user_feedback", query)
        self.assertEqual(params, (7, "problem", "Map search freezes."))

    @patch("app.models.feedback_model.Database")
    def test_recent_for_user_adds_display_date(self, database_class):
        db = FakeFeedbackDatabase(
            rows=[
                {
                    "id": 4,
                    "feedback_type": "compliment",
                    "message": "Great experience.",
                    "status": "new",
                    "created_at": datetime(2026, 12, 21, 10, 0),
                }
            ]
        )
        database_class.return_value = db

        rows = FeedbackModel().recent_for_user(7)

        self.assertEqual(rows[0]["display_date"], "21 Dec 2026")
        kind, query, params = db.calls[0]
        self.assertEqual(kind, "fetch_all")
        self.assertIn("FROM user_feedback WHERE user_id = %s", query)
        self.assertEqual(params, (7, 5))


if __name__ == "__main__":
    unittest.main()
