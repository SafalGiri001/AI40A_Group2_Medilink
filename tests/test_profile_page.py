import unittest
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch

from flask import Blueprint, Flask

from app.extensions import csrf, limiter
from app.routes.profile_routes import ProfileRoutes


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
                ("/privacy-policy", "privacy"),
                ("/terms-of-use", "terms"),
                ("/first-aid", "first_aid"),
            ],
        )
    )
    app.register_blueprint(_stub_blueprint("doctors", [("/doctors", "search")]))
    app.register_blueprint(_stub_blueprint("calendar", [("/calendar", "index")]))
    app.register_blueprint(_stub_blueprint("map", [("/map", "facility_map")]))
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
                ("/emergencyfinder", "emergency_finder"),
                ("/emergency-qr", "emergency_qr"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "hospital",
            [
                ("/hospitalprofile", "profile"),
                ("/hospitalprofile/<int:hospital_id>", "profile_by_id"),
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


if __name__ == "__main__":
    unittest.main()
