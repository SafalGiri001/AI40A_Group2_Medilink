import unittest
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch

from flask import Blueprint, Flask
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import csrf, limiter
from app.models import UserModel
from app.routes import ProfileRoutes


ROOT = Path(__file__).resolve().parents[1]


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)
    for rule, endpoint in routes:
        bp.add_url_rule(rule, endpoint, lambda: "")
    return bp


def create_profile_app():
    app = Flask(
        "medilink-profile-tests",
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
                ("/", "home"),
                ("/about", "about"),
                ("/contact", "contact"),
                ("/privacy-policy", "privacy"),
                ("/terms-of-use", "terms"),
                ("/first-aid", "first_aid"),
            ],
        )
    )
    app.register_blueprint(_stub_blueprint("doctors", [("/doctors", "search")]))
    app.register_blueprint(_stub_blueprint("map", [("/map", "facility_map"), ("/hospitalsearch", "hospital_search")]))
    app.register_blueprint(_stub_blueprint("dashboard", [("/dashboard", "dashboard")]))
    app.register_blueprint(
        _stub_blueprint("prescriptions", [("/prescription-checker", "checker")])
    )
    app.register_blueprint(
        _stub_blueprint(
            "prescription_records", [("/prescriptions", "dashboard")]
        )
    )
    app.register_blueprint(_stub_blueprint("vault", [("/vault", "vault")]))
    app.register_blueprint(
        _stub_blueprint("health_history", [("/health-history", "index")])
    )
    app.register_blueprint(
        _stub_blueprint(
            "emergency",
            [
                ("/emergency-contact", "emergency_contact"),
                ("/emergency-support", "emergency_support"),
                ("/emergency-qr", "emergency_qr"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "auth",
            [("/login", "login"), ("/signup", "signup"), ("/logout", "logout")],
        )
    )

    profile_routes = ProfileRoutes()
    profile_routes.register()
    app.register_blueprint(profile_routes.bp)

    return app, profile_routes.controller


STORED_USER = {
    "id": 1,
    "name": "Asha Rai",
    "email": "asha@example.com",
    "password": "hashed",
    "role": "user",
    "date_of_birth": date(1998, 4, 12),
    "phone": "+977 9812345678",
    "address": "Lalitpur",
    "allergies": "Penicillin",
}


class ProfilePageTests(unittest.TestCase):
    def setUp(self):
        self.app, self.controller = create_profile_app()
        self.controller.vault_model = MagicMock()
        self.controller.vault_model.health_profile_for_user.return_value = {}
        self.client = self.app.test_client()

    def _log_in(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

    def test_profile_requires_login(self):
        response = self.client.get("/profile")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_profile_uses_the_shared_header_menu_and_footer(self):
        self._log_in()
        self.controller.user_model.find_by_id = lambda user_id: STORED_USER

        response = self.client.get("/profile")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)

        self.assertIn('class="top-header"', html)
        self.assertIn('class="page-footer"', html)
        self.assertIn('id="portalMenu"', html)
        self.assertIn("portal-menu.js", html)
        self.assertIn("portal.css", html)
        self.assertIn('href="/dashboard"', html)
        self.assertIn('aria-current="page"', html)
        self.assertNotIn('href="#"', html)
        self.assertNotIn('class="sidebar"', html)
        self.assertNotIn('class="topbar"', html)

    def test_profile_keeps_every_field_and_the_post_action(self):
        self._log_in()
        self.controller.user_model.find_by_id = lambda user_id: STORED_USER

        response = self.client.get("/profile")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)

        self.assertIn('action="/profile"', html)
        self.assertIn('method="post"', html)
        self.assertIn('name="csrf_token"', html)
        self.assertIn('name="name" value="Asha Rai"', html)
        self.assertIn('name="dob" value="1998-04-12"', html)
        self.assertIn('name="email" value="asha@example.com"', html)
        self.assertIn('name="phone" value="+977 9812345678"', html)
        self.assertIn('name="address" value="Lalitpur"', html)
        self.assertIn('name="allergies" value="Penicillin"', html)
        self.assertIn('type="reset"', html)
        self.assertIn('type="submit"', html)

    def test_valid_post_saves_the_profile(self):
        self._log_in()

        with patch("app.controllers.profile_controller.UserModel") as user_model_class:
            user_model_class.return_value.email_exists.return_value = False

            response = self.client.post(
                "/profile",
                data={
                    "name": "Asha Rai",
                    "dob": "1998-04-12",
                    "email": "asha@example.com",
                    "phone": "+977 9812345678",
                    "address": "Lalitpur",
                    "allergies": "Penicillin, Aspirin",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/profile", response.headers["Location"])
        user_model_class.return_value.update_profile.assert_called_once_with(1)
        with self.client.session_transaction() as session:
            self.assertEqual(session["user_name"], "Asha Rai")
            self.assertEqual(session["user_email"], "asha@example.com")

    def test_overlong_profile_fields_are_rejected(self):
        self._log_in()
        cases = [
            ("name", "A" * 101, "Full name must be 100 characters or fewer."),
            ("email", f"{'a' * 95}@example.com", "Email address must be 100 characters or fewer."),
            ("phone", "+977 " + "9" * 20, "Phone number must be 20 characters or fewer."),
            ("address", "A" * 256, "Address must be 255 characters or fewer."),
            (
                "allergies",
                "A" * 501,
                "Known allergies must be 500 characters or fewer.",
            ),
        ]
        for field, value, message in cases:
            with self.subTest(field=field):
                payload = {
                    "name": "Asha Rai",
                    "dob": "1998-04-12",
                    "email": "asha@example.com",
                    "phone": "+977 9812345678",
                    "address": "Lalitpur",
                }
                payload[field] = value
                with patch(
                    "app.controllers.profile_controller.UserModel"
                ) as user_model_class:
                    response = self.client.post("/profile", data=payload)

                self.assertEqual(response.status_code, 400)
                self.assertIn(message, response.get_data(as_text=True))
                user_model_class.return_value.update_profile.assert_not_called()

    def test_invalid_post_keeps_what_the_user_typed(self):
        self._log_in()

        response = self.client.post(
            "/profile",
            data={
                "name": "Asha Rai",
                "dob": "",
                "email": "not-an-email",
                "phone": "+977 9812345678",
                "address": "Lalitpur",
            },
        )

        self.assertEqual(response.status_code, 400)
        html = response.get_data(as_text=True)
        self.assertIn('name="name" value="Asha Rai"', html)
        self.assertIn('name="email" value="not-an-email"', html)
        self.assertNotIn('value="None"', html)
        self.assertIn("Enter a valid email address.", html)

    def test_profile_page_includes_change_password_form(self):
        self._log_in()
        self.controller.user_model.find_by_id = lambda user_id: STORED_USER

        response = self.client.get("/profile")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('action="/profile/password"', html)
        self.assertIn('name="currentPassword"', html)
        self.assertIn('name="newPassword"', html)
        self.assertIn('name="confirmPassword"', html)
        self.assertIn('name="csrf_token"', html)

    def test_change_password_requires_login(self):
        response = self.client.post(
            "/profile/password",
            data={
                "currentPassword": "OldPass123",
                "newPassword": "NewPass456",
                "confirmPassword": "NewPass456",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_change_password_rejects_wrong_current_password(self):
        self._log_in()
        record = dict(STORED_USER, password=generate_password_hash("OldPass123"))
        self.controller.user_model.find_by_id = lambda user_id: record

        with patch.object(
            self.controller.user_model, "change_password"
        ) as change_password:
            response = self.client.post(
                "/profile/password",
                data={
                    "currentPassword": "WrongPass123",
                    "newPassword": "NewPass456",
                    "confirmPassword": "NewPass456",
                },
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn(
            "Current password is incorrect.", response.get_data(as_text=True)
        )
        change_password.assert_not_called()

    def test_change_password_validates_new_password_rules(self):
        self._log_in()
        record = dict(STORED_USER, password=generate_password_hash("OldPass123"))
        self.controller.user_model.find_by_id = lambda user_id: record
        cases = [
            (
                {
                    "currentPassword": "OldPass123",
                    "newPassword": "short",
                    "confirmPassword": "short",
                },
                "New password must be at least 8 characters and include a letter and a number.",
            ),
            (
                {
                    "currentPassword": "OldPass123",
                    "newPassword": "allletters",
                    "confirmPassword": "allletters",
                },
                "New password must be at least 8 characters and include a letter and a number.",
            ),
            (
                {
                    "currentPassword": "OldPass123",
                    "newPassword": "NewPass456",
                    "confirmPassword": "Different456",
                },
                "New passwords do not match.",
            ),
            (
                {
                    "currentPassword": "OldPass123",
                    "newPassword": "OldPass123",
                    "confirmPassword": "OldPass123",
                },
                "New password must be different from your current password.",
            ),
        ]

        for payload, message in cases:
            with self.subTest(message=message):
                with patch.object(
                    self.controller.user_model, "change_password"
                ) as change_password:
                    response = self.client.post("/profile/password", data=payload)

                self.assertEqual(response.status_code, 400)
                self.assertIn(message, response.get_data(as_text=True))
                change_password.assert_not_called()

    def test_change_password_updates_hash_for_valid_input(self):
        self._log_in()
        record = dict(STORED_USER, password=generate_password_hash("OldPass123"))
        self.controller.user_model.find_by_id = lambda user_id: record

        with patch.object(
            self.controller.user_model, "change_password"
        ) as change_password:
            response = self.client.post(
                "/profile/password",
                data={
                    "currentPassword": "OldPass123",
                    "newPassword": "NewPass456",
                    "confirmPassword": "NewPass456",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/profile", response.headers["Location"])
        change_password.assert_called_once_with(1, "NewPass456")

    def test_profile_requires_a_server_session(self):
        response = self.client.get("/profile")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    @patch("app.controllers.profile_controller.UserModel")
    def test_profile_updates_the_current_user(self, user_model_class):
        user_model = user_model_class.return_value
        user_model.email_exists.return_value = False
        with self.client.session_transaction() as session:
            session["user_id"] = 7

        response = self.client.post(
            "/profile",
            data={
                "name": "Asha Rai",
                "email": "asha@example.com",
                "dob": "1995-04-12",
                "phone": "+977 9812345678",
                "address": "Lalitpur",
            },
        )

        self.assertEqual(response.status_code, 302)
        user_model.email_exists.assert_called_once_with(exclude_id=7)
        user_model.update_profile.assert_called_once_with(7)

    @patch("app.controllers.profile_controller.UserModel")
    def test_profile_rejects_invalid_values(self, user_model_class):
        with self.client.session_transaction() as session:
            session["user_id"] = 7

        response = self.client.post(
            "/profile",
            data={
                "name": "",
                "email": "not-an-email",
                "dob": "2099-01-01",
                "phone": "abc",
                "address": "",
            },
        )

        self.assertEqual(response.status_code, 400)
        user_model_class.return_value.email_exists.assert_not_called()
        user_model_class.return_value.update_profile.assert_not_called()


class ChangePasswordModelTests(unittest.TestCase):
    @patch("app.models.user_model.Database")
    def test_change_password_stores_a_hash_not_the_plain_text(self, database):
        UserModel.change_password(5, "NewPass456")

        sql, params = database.return_value.execute.call_args[0]
        self.assertIn("UPDATE users SET password=%s WHERE id=%s", sql)
        stored_hash, user_id = params
        self.assertNotEqual(stored_hash, "NewPass456")
        self.assertTrue(check_password_hash(stored_hash, "NewPass456"))
        self.assertEqual(user_id, 5)
        database.return_value.close.assert_called_once()


class UserModelSaveTests(unittest.TestCase):
    def test_save_creates_user_and_patient_in_one_transaction(self):
        calls = []

        class FakeDatabase:
            def __init__(self):
                self.transaction_entered = False
                self.commits = 0

            @contextmanager
            def transaction(self):
                self.transaction_entered = True
                yield self
                self.commits += 1

            def execute(self, query, params=None):
                calls.append((query, params))
                return 42

            def close(self):
                pass

        fake_db = FakeDatabase()
        user = UserModel("Asha Rai", "asha@example.com", "Pass1234")
        with patch("app.models.user_model.Database", return_value=fake_db):
            user_id = user.save()

        self.assertEqual(user_id, 42)
        self.assertTrue(fake_db.transaction_entered)
        self.assertEqual(fake_db.commits, 1)
        self.assertEqual(len(calls), 2)
        self.assertIn("INSERT INTO users", calls[0][0])
        self.assertIn("INSERT INTO patients", calls[1][0])
        self.assertEqual(calls[1][1][0], 42)
        self.assertEqual(calls[1][1][1], "ML-00042")
        self.assertEqual(calls[1][1][2:], ("Asha Rai", "asha@example.com"))


if __name__ == "__main__":
    unittest.main()
