import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask
from itsdangerous import URLSafeSerializer

from app import add_security_headers
from app.controllers.emergency_controller import (
    EmergencyController,
    make_emergency_token,
    read_emergency_token,
)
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
    "emergency_qr_version": 0,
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
        _stub_blueprint("calendar", [("/calendar", "index", "calendar")])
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
        _stub_blueprint("feedback", [("/feedback", "index", "feedback")])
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

    def token_for(self, user_id=7, version=0):
        with self.app.test_request_context():
            return make_emergency_token(user_id, version)

    def signed_token(self, data):
        with self.app.test_request_context():
            return URLSafeSerializer(
                self.app.secret_key, salt="medilink-emergency-card"
            ).dumps(data)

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
        self.assertIn("These details are encoded in your emergency QR code.", html)
        self.assertNotIn("public emergency card", html)
        self.assertRegex(
            html,
            r'<form[^>]*method="POST"[^>]*action="/emergency-qr/rotate"[^>]*id="qrRegenerateForm"',
        )
        self.assertIn('name="csrf_token"', html)
        self.assertIn("Regenerate QR", html)

    def test_regenerate_form_requires_confirmation(self):
        script = (
            ROOT / "app" / "static" / "js" / "emergency-qr.js"
        ).read_text(encoding="utf-8")

        self.assertIn("qrRegenerateForm", script)
        self.assertIn("window.confirm", script)
        self.assertIn("event.preventDefault()", script)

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
        ), patch.object(UserModel, "update_emergency_info") as update, self.assertLogs(
            "medilink.emergency_qr", level="INFO"
        ) as logs:
            response = self.client.post(
                "/emergency-qr",
                data=payload,
                headers={"User-Agent": "test-agent/1.0"},
            )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/emergency-qr"))
        update.assert_called_once_with(USER_ROW["id"], payload)
        log_text = "\n".join(logs.output)
        self.assertIn("event=qr_details_saved", log_text)
        self.assertIn("user_id=7", log_text)
        self.assertIn("ip=127.0.0.1", log_text)
        self.assertIn("user_agent=test-agent/1.0", log_text)
        for private_value in ("Peanuts", "Type 1 diabetes", "Insulin", "Ram Rai"):
            self.assertNotIn(private_value, log_text)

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
        for path, expected_format in (
            ("/emergency-qr/not-a-valid-token/image.svg", "svg"),
            ("/emergency-qr/not-a-valid-token/image.png", "png"),
        ):
            with self.subTest(path=path), self.assertLogs(
                "medilink.emergency_qr", level="INFO"
            ) as logs:
                response = self.client.get(path)

            self.assertEqual(response.status_code, 404)
            log_text = "\n".join(logs.output)
            self.assertIn("event=qr_image_fetch_rejected", log_text)
            self.assertIn("reason=invalid_token", log_text)
            self.assertIn(f"format={expected_format}", log_text)
            self.assertIn("ip=127.0.0.1", log_text)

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

    def test_token_round_trip_and_invalid_versions(self):
        token = self.token_for(7, 3)
        with self.app.test_request_context():
            self.assertEqual(read_emergency_token(token), (7, 3))

        for data in (
            {"uid": 7, "v": -1},
            {"uid": 7, "v": "0"},
            {"uid": 7, "v": True},
            {"uid": 7},
            {"uid": 0, "v": 0},
        ):
            with self.subTest(data=data):
                bad_token = self.signed_token(data)
                with self.app.test_request_context():
                    self.assertIsNone(read_emergency_token(bad_token))

    def test_stale_token_version_returns_not_found_for_images(self):
        token = self.token_for(7, 0)
        stale_row = {**PROFILE_ROW, "emergency_qr_version": 1}
        with patch.object(
            UserModel, "find_emergency_profile", return_value=stale_row
        ):
            for suffix, expected_format in (("image.svg", "svg"), ("image.png", "png")):
                with self.subTest(suffix=suffix), self.assertLogs(
                    "medilink.emergency_qr", level="INFO"
                ) as logs:
                    response = self.client.get(
                        f"/emergency-qr/{token}/{suffix}"
                    )

                self.assertEqual(response.status_code, 404)
                log_text = "\n".join(logs.output)
                self.assertIn("event=qr_image_fetch_rejected", log_text)
                self.assertIn("user_id=7", log_text)
                self.assertIn("reason=stale_token", log_text)
                self.assertIn("stored_version=1", log_text)
                self.assertIn(f"format={expected_format}", log_text)

    def test_deleted_user_returns_not_found_for_images(self):
        token = self.token_for()
        with patch.object(UserModel, "find_emergency_profile", return_value=None):
            for suffix, expected_format in (("image.svg", "svg"), ("image.png", "png")):
                with self.subTest(suffix=suffix), self.assertLogs(
                    "medilink.emergency_qr", level="INFO"
                ) as logs:
                    response = self.client.get(
                        f"/emergency-qr/{token}/{suffix}"
                    )

                self.assertEqual(response.status_code, 404)
                log_text = "\n".join(logs.output)
                self.assertIn("event=qr_image_fetch_rejected", log_text)
                self.assertIn("user_id=7", log_text)
                self.assertIn("reason=user_missing", log_text)
                self.assertIn(f"format={expected_format}", log_text)

    def test_image_fetch_logs_audit_event(self):
        token = self.token_for()
        for suffix, expected_format in (("image.svg", "svg"), ("image.png", "png")):
            with self.subTest(format=expected_format):
                with patch.object(
                    UserModel, "find_emergency_profile", return_value=PROFILE_ROW
                ), self.assertLogs("medilink.emergency_qr", level="INFO") as logs:
                    response = self.client.get(
                        f"/emergency-qr/{token}/{suffix}?download=1",
                        headers={"User-Agent": "test-agent/1.0"},
                    )

                self.assertEqual(response.status_code, 200)
                log_text = "\n".join(logs.output)
                self.assertIn("event=qr_image_fetch", log_text)
                self.assertIn("user_id=7", log_text)
                self.assertIn("token_version=0", log_text)
                self.assertIn(f"format={expected_format}", log_text)
                self.assertIn("download=True", log_text)
                self.assertIn("ip=127.0.0.1", log_text)
                self.assertIn("user_agent=test-agent/1.0", log_text)
                for private_value in (
                    "Penicillin",
                    "Asthma",
                    "Salbutamol",
                    "Sita Sharma",
                ):
                    self.assertNotIn(private_value, log_text)

    def test_audit_log_sanitizes_and_truncates_user_agent(self):
        self.assertEqual(
            EmergencyController._audit_value("client\nINFO\tforged"),
            "client INFO forged",
        )
        self.assertEqual(EmergencyController._audit_value("z" * 200), "z" * 120)

        token = self.token_for()
        user_agent = "client/1.0 " + "z" * 200
        with patch.object(
            UserModel, "find_emergency_profile", return_value=PROFILE_ROW
        ), self.assertLogs("medilink.emergency_qr", level="INFO") as logs:
            response = self.client.get(
                f"/emergency-qr/{token}/image.svg?download=1",
                headers={"User-Agent": user_agent},
            )

        self.assertEqual(response.status_code, 200)
        log_text = "\n".join(logs.output)
        self.assertIn("user_agent=client/1.0 z", log_text)
        self.assertNotIn("z" * 121, log_text)

    def test_rotate_requires_login_and_post(self):
        response = self.client.post("/emergency-qr/rotate")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

        self.log_in()
        response = self.client.get("/emergency-qr/rotate")
        self.assertEqual(response.status_code, 405)

    def test_rotation_updates_version_flashes_and_logs(self):
        self.log_in()
        with patch.object(UserModel, "find_by_id", return_value=USER_ROW), patch.object(
            UserModel, "find_emergency_profile", return_value=PROFILE_ROW
        ), patch.object(
            UserModel, "rotate_emergency_token"
        ) as rotate, self.assertLogs(
            "medilink.emergency_qr", level="INFO"
        ) as logs:
            response = self.client.post(
                "/emergency-qr/rotate",
                follow_redirects=True,
                headers={"User-Agent": "test-agent/1.0"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "Your emergency QR image links were regenerated. Previously shared image links no longer work.",
            response.get_data(as_text=True),
        )
        self.assertNotIn("Old printed copies no longer work", response.get_data(as_text=True))
        rotate.assert_called_once_with(7)
        log_text = "\n".join(logs.output)
        self.assertIn("event=qr_token_rotate", log_text)
        self.assertIn("user_id=7", log_text)
        self.assertIn("ip=127.0.0.1", log_text)
        self.assertIn("user_agent=test-agent/1.0", log_text)

    def test_update_emergency_info_writes_users_and_qr_table(self):
        calls = []

        class FakeDatabase:
            def __init__(self):
                self.transaction_entered = False

            @contextmanager
            def transaction(self):
                self.transaction_entered = True
                yield self

            def execute(self, query, params=None):
                calls.append((query, params))

            def close(self):
                pass

        fake_db = FakeDatabase()
        info = {
            "blood_group": "A+",
            "allergies": "Peanuts",
            "medical_conditions": "",
            "medications": "",
            "emergency_contact_name": "",
            "emergency_contact_phone": "",
        }
        with patch("app.models.user_model.Database", return_value=fake_db):
            UserModel().update_emergency_info(7, info)

        self.assertTrue(fake_db.transaction_entered)
        self.assertEqual(len(calls), 2)
        self.assertIn("INSERT INTO patient_health_profiles", calls[0][0])
        self.assertIn("Peanuts", calls[0][1])
        self.assertIn("UPDATE users SET allergies", calls[1][0])
        self.assertEqual(calls[1][1], ("Peanuts", 7))

    def test_find_emergency_profile_reads_canonical_allergies_and_version(self):
        captured = {}

        class FakeDatabase:
            def fetch_one(self, query, params=None):
                captured["query"] = query
                captured["params"] = params
                return {
                    "id": 7,
                    "allergies": "Peanuts",
                    "emergency_qr_version": 2,
                }

            def close(self):
                pass

        with patch("app.models.user_model.Database", return_value=FakeDatabase()):
            row = UserModel().find_emergency_profile(7)

        self.assertEqual(row["allergies"], "Peanuts")
        self.assertEqual(row["emergency_qr_version"], 2)
        self.assertIn("u.allergies AS allergies", captured["query"])
        self.assertNotIn("COALESCE", captured["query"])
        self.assertIn("u.emergency_qr_version", captured["query"])
        self.assertEqual(captured["params"], (7,))

    def test_update_profile_syncs_allergies_to_qr_table(self):
        calls = []

        class FakeDatabase:
            def __init__(self):
                self.transaction_entered = False

            @contextmanager
            def transaction(self):
                self.transaction_entered = True
                yield self

            def execute(self, query, params=None):
                calls.append((query, params))

            def close(self):
                pass

        fake_db = FakeDatabase()
        user = UserModel(
            name="Asha Rai",
            email="asha@example.com",
            allergies="",
        )
        with patch("app.models.user_model.Database", return_value=fake_db):
            user.update_profile(7)

        self.assertTrue(fake_db.transaction_entered)
        self.assertEqual(len(calls), 2)
        self.assertIn("UPDATE users", calls[0][0])
        self.assertEqual(calls[0][1][-2:], ("", 7))
        self.assertIn("INSERT INTO patient_health_profiles", calls[1][0])
        self.assertIn(
            "ON DUPLICATE KEY UPDATE allergies = VALUES(allergies)",
            " ".join(calls[1][0].split()),
        )
        self.assertEqual(calls[1][1], (7, ""))

    def test_update_profile_with_changed_email_resets_verification(self):
        calls = []

        class FakeDatabase:
            def __init__(self):
                self.transaction_entered = False

            @contextmanager
            def transaction(self):
                self.transaction_entered = True
                yield self

            def execute(self, query, params=None):
                calls.append((query, params))

            def close(self):
                pass

        user = UserModel(
            name="Asha Rai",
            email="new-asha@example.com",
            allergies="Penicillin",
        )
        with patch("app.models.user_model.Database", return_value=FakeDatabase()):
            user.update_profile(7, email_changed=True)

        query = " ".join(calls[0][0].split())
        self.assertIn("email_verified=0", query)
        self.assertEqual(calls[0][1][1], "new-asha@example.com")
        self.assertIn("INSERT INTO patient_health_profiles", calls[1][0])

    def test_rotate_emergency_token_increments_version_in_database(self):
        calls = []

        class FakeDatabase:
            def execute(self, query, params=None):
                calls.append((query, params))

            def close(self):
                pass

        with patch("app.models.user_model.Database", return_value=FakeDatabase()):
            UserModel().rotate_emergency_token(7)

        self.assertEqual(len(calls), 1)
        self.assertIn(
            "emergency_qr_version = emergency_qr_version + 1",
            " ".join(calls[0][0].split()),
        )
        self.assertEqual(calls[0][1], (7,))


if __name__ == "__main__":
    unittest.main()
