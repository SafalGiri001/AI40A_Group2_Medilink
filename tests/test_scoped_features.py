import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from app.routes.auth_routes import AuthRoutes
from app.routes.emergency_routes import EmergencyRoutes
from app.routes.hospital_routes import HospitalRoutes
from app.routes.profile_routes import ProfileRoutes


ROOT = Path(__file__).resolve().parents[1]


def create_test_app():
    app = Flask(
        "medilink-tests",
        template_folder=str(ROOT / "app" / "templates"),
        static_folder=str(ROOT / "app" / "static"),
    )
    app.secret_key = "test-secret"

    pages = Blueprint("pages", __name__)

    @pages.get("/")
    def home():
        return "home"

    @pages.get("/privacy-policy")
    def privacy():
        return "privacy"

    @pages.get("/terms-of-use")
    def terms():
        return "terms"

    app.register_blueprint(pages)

    for routes_class in (
        AuthRoutes,
        ProfileRoutes,
        EmergencyRoutes,
        HospitalRoutes,
    ):
        routes = routes_class()
        routes.register()
        app.register_blueprint(routes.bp)

    return app


class ScopedFeatureTests(unittest.TestCase):
    def setUp(self):
        self.app = create_test_app()
        self.client = self.app.test_client()

    def test_profile_requires_a_server_session(self):
        response = self.client.get("/profile")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    @patch("app.controllers.auth_controller.AuthModel.authenticate")
    def test_login_creates_a_session_and_opens_profile(self, authenticate):
        authenticate.return_value = {
            "id": 7,
            "name": "Asha Rai",
            "email": "asha@example.com",
        }

        response = self.client.post(
            "/login",
            data={
                "email": "asha@example.com",
                "password": "correct-password",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/profile")
        with self.client.session_transaction() as session:
            self.assertEqual(session["user_id"], 7)
            self.assertEqual(session["user_name"], "Asha Rai")

        with patch(
            "app.controllers.profile_controller.ProfileModel.get_by_id"
        ) as get_profile:
            get_profile.return_value = {
                "id": 7,
                "name": "Asha Rai",
                "email": "asha@example.com",
                "date_of_birth": "1995-04-12",
                "phone": "+977 9812345678",
                "address": "Lalitpur",
            }
            profile_response = self.client.get("/profile")

        self.assertEqual(profile_response.status_code, 200)
        self.assertIn(b"Asha Rai", profile_response.data)
        get_profile.assert_called_once_with(7)

    @patch("app.controllers.auth_controller.AuthModel.create_user")
    def test_signup_creates_a_database_user(self, create_user):
        response = self.client.post(
            "/signup",
            data={
                "name": "Asha Rai",
                "email": "asha@example.com",
                "password": "correct-password",
                "confirm_password": "correct-password",
                "terms": "on",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/login")
        create_user.assert_called_once_with(
            "Asha Rai",
            "asha@example.com",
            "correct-password",
        )

    @patch("app.controllers.auth_controller.AuthModel.authenticate")
    def test_invalid_login_does_not_create_a_session(self, authenticate):
        authenticate.return_value = None

        response = self.client.post(
            "/login",
            data={
                "email": "asha@example.com",
                "password": "wrong-password",
            },
        )

        self.assertEqual(response.status_code, 401)
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)

    def test_logout_clears_the_session(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 7

        response = self.client.get("/logout")

        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)

    @patch("app.controllers.profile_controller.ProfileModel.update")
    def test_profile_updates_the_current_user(self, update):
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
        update.assert_called_once()
        self.assertEqual(update.call_args.args[0], 7)
        self.assertEqual(update.call_args.args[1], "Asha Rai")

    @patch("app.controllers.profile_controller.ProfileModel.update")
    def test_profile_rejects_invalid_values(self, update):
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
        update.assert_not_called()

    @patch("app.controllers.emergency_controller.FacilityModel.get_all")
    def test_emergency_finder_passes_filters_to_the_model(self, get_all):
        get_all.return_value = []

        response = self.client.get("/emergencyfinder?radius=5&sort=name")

        self.assertEqual(response.status_code, 200)
        get_all.assert_called_once_with(radius_km=5, sort="name")

    @patch("app.controllers.hospital_controller.HospitalModel.get_by_id")
    def test_hospital_profile_uses_the_canonical_url(self, get_by_id):
        get_by_id.return_value = {
            "id": 4,
            "name": "Test Hospital",
            "city": "Kathmandu",
            "overview": "Overview",
            "address": "Test address",
            "phone": "123",
            "opd_hours": "8-5",
            "er_hours": "24 hours",
            "emergency_phone": "911",
            "departments": [],
            "facilities": [],
        }

        response = self.client.get("/hospitalprofile/4")

        self.assertEqual(response.status_code, 200)
        get_by_id.assert_called_once_with(4)
        self.assertIn(b"Test Hospital", response.data)


if __name__ == "__main__":
    unittest.main()
