import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask

from app import add_security_headers
from app.controllers.emergency_controller import make_emergency_token
from app.extensions import csrf, limiter
from app.models.user_model import UserModel
from app.routes.emergency_routes import EmergencyRoutes


ROOT = Path(__file__).resolve().parents[1]

USER_ROW = {
    "id": 7,
    "name": "Asha Rai",
    "email": "asha@example.com",
    "phone": "9800000000",
}

PROFILE_ROW = {
    "id": 7,
    "name": "Asha Rai",
    "phone": "9800000000",
    "blood_group": "O+",
    "allergies": "Penicillin",
    "medical_conditions": "Asthma",
    "medications": "Salbutamol inhaler",
    "emergency_contact_name": "Sita Sharma",
    "emergency_contact_phone": "+977 9812345678",
    "emergency_updated_at": "2026-12-18 10:00:00",
}


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)
    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)
    return bp


def create_emergency_qr_app():
    app = Flask(
        "medilink-emergency-qr-tests",
        template_folder=str(ROOT / "app" / "templates"),
        static_folder=str(ROOT / "app" / "static"),
    )
    app.secret_key = "test-secret"
    app.config["WTF_CSRF_ENABLED"] = False
    app.config["RATELIMIT_ENABLED"] = False
    csrf.init_app(app)
    limiter.init_app(app)
    app.after_request(add_security_headers)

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

    emergency_routes = EmergencyRoutes()
    emergency_routes.register()
    app.register_blueprint(emergency_routes.bp)

    return app


class EmergencyQRTests(unittest.TestCase):
    def setUp(self):
        self.app = create_emergency_qr_app()
        self.client = self.app.test_client()

    def log_in(self):
        with self.client.session_transaction() as session:
            session["user_id"] = USER_ROW["id"]
            session["user_name"] = USER_ROW["name"]

    def token_for(self, user_id=7):
        with self.app.test_request_context():
            return make_emergency_token(user_id)

    def test_logged_out_page_redirects_to_login(self):
        response = self.client.get("/emergency-qr")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_get_shows_saved_details_in_the_portal_shell(self):
        self.log_in()
        with patch.object(UserModel, "find_by_id", return_value=USER_ROW), patch.object(
            UserModel, "find_emergency_profile", return_value=PROFILE_ROW
        ):
            response = self.client.get("/emergency-qr")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        for value in (
            "Asha Rai",
            "O+",
            "Penicillin",
            "Asthma",
            "Salbutamol inhaler",
            "Sita Sharma",
            "+977 9812345678",
        ):
            self.assertIn(value, html)
        self.assertIn('id="portalMenu"', html)
        self.assertIn("js/portal-menu.js", html)
        self.assertNotIn("support-sidebar", html)
        self.assertRegex(html, r'<form[^>]*method="post"[^>]*action="/logout"')
        self.assertNotRegex(html, r'<a[^>]*href="/logout"')

    def test_saving_valid_details_updates_profile_and_redirects(self):
        self.log_in()
        payload = {
            "blood_group": "A+",
            "allergies": "Peanuts",
            "medical_conditions": "Type 1 diabetes",
            "medications": "Insulin",
            "emergency_contact_name": "Ram Rai",
            "emergency_contact_phone": "+977 9800000001",
        }
        with patch.object(UserModel, "find_by_id", return_value=USER_ROW), patch.object(
            UserModel, "find_emergency_profile", return_value=PROFILE_ROW
        ), patch.object(UserModel, "update_emergency_info") as update:
            response = self.client.post("/emergency-qr", data=payload)

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/emergency-qr"))
        update.assert_called_once_with(USER_ROW["id"], payload)

    def test_invalid_forms_return_errors(self):
        self.log_in()
        base = {
            "blood_group": "A+",
            "allergies": "Peanuts",
            "medical_conditions": "",
            "medications": "",
            "emergency_contact_name": "",
            "emergency_contact_phone": "",
        }
        cases = [
            (
                {"blood_group": "XY"},
                "Choose a valid blood group.",
            ),
            (
                {"emergency_contact_name": "Ram Rai"},
                "Enter both the emergency contact name and phone number, or leave both blank.",
            ),
            (
                {"emergency_contact_phone": "+977 9800000001"},
                "Enter both the emergency contact name and phone number, or leave both blank.",
            ),
            (
                {"allergies": "A" * 501},
                "Allergies must be 500 characters or fewer.",
            ),
            (
                {"medical_conditions": "B" * 501},
                "Medical conditions must be 500 characters or fewer.",
            ),
            (
                {"emergency_contact_name": "C" * 121, "emergency_contact_phone": "9800000001"},
                "Emergency contact name must be 120 characters or fewer.",
            ),
            (
                {"emergency_contact_name": "Ram Rai", "emergency_contact_phone": "9" * 31},
                "Emergency contact phone must be 30 characters or fewer.",
            ),
        ]
        for changes, expected_error in cases:
            with self.subTest(error=expected_error, changes=list(changes)):
                data = {**base, **changes}
                with patch.object(
                    UserModel, "find_by_id", return_value=USER_ROW
                ), patch.object(
                    UserModel, "find_emergency_profile", return_value=PROFILE_ROW
                ), patch.object(UserModel, "update_emergency_info") as update:
                    response = self.client.post("/emergency-qr", data=data)

                self.assertEqual(response.status_code, 400)
                self.assertIn(expected_error, response.get_data(as_text=True))
                update.assert_not_called()

    def test_svg_endpoint_returns_svg_and_attachment_variant(self):
        token = self.token_for()
        with patch.object(UserModel, "find_emergency_profile", return_value=PROFILE_ROW):
            response = self.client.get(f"/emergency-qr/{token}/image.svg")
            download = self.client.get(
                f"/emergency-qr/{token}/image.svg?download=1"
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "image/svg+xml")
        self.assertIn(b"<svg", response.data)
        self.assertNotIn("Content-Disposition", response.headers)
        self.assertEqual(download.status_code, 200)
        self.assertEqual(
            download.headers["Content-Disposition"],
            'attachment; filename="medilink-emergency-qr.svg"',
        )

    def test_png_endpoint_returns_png_and_attachment_variant(self):
        token = self.token_for()
        with patch.object(UserModel, "find_emergency_profile", return_value=PROFILE_ROW):
            response = self.client.get(f"/emergency-qr/{token}/image.png")
            download = self.client.get(
                f"/emergency-qr/{token}/image.png?download=1"
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "image/png")
        self.assertTrue(response.data.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertNotIn("Content-Disposition", response.headers)
        self.assertEqual(download.status_code, 200)
        self.assertEqual(
            download.headers["Content-Disposition"],
            'attachment; filename="medilink-emergency-qr.png"',
        )

    def test_bad_token_returns_not_found(self):
        for path in (
            "/emergency-qr/not-a-valid-token/image.svg",
            "/emergency-qr/not-a-valid-token/image.png",
        ):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 404)

    def test_qr_changes_when_saved_profile_changes(self):
        token = self.token_for()
        updated_profile = {
            **PROFILE_ROW,
            "emergency_updated_at": "2026-12-18 10:05:00",
        }
        with patch.object(UserModel, "find_emergency_profile", return_value=PROFILE_ROW):
            first = self.client.get(f"/emergency-qr/{token}/image.png").data
        with patch.object(
            UserModel, "find_emergency_profile", return_value=updated_profile
        ):
            second = self.client.get(f"/emergency-qr/{token}/image.png").data

        self.assertNotEqual(first, second)


if __name__ == "__main__":
    unittest.main()
