import unittest
from datetime import date
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from flask import Blueprint, Flask
from werkzeug.datastructures import FileStorage
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import csrf, limiter
from app.models.user_model import UserModel
from app.routes.profile_routes import ProfileRoutes
from app.utils import profile_photos
from app.utils.profile_photos import UploadError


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
    app.register_blueprint(_stub_blueprint("calendar", [("/calendar", "index")]))
    app.register_blueprint(
        _stub_blueprint(
            "map",
            [("/map", "facility_map"), ("/hospitalsearch", "hospital_search")],
        )
    )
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
        _stub_blueprint("feedback", [("/feedback", "index")])
    )
    app.register_blueprint(
        _stub_blueprint("health_history", [("/health-history", "index")])
    )
    app.register_blueprint(
        _stub_blueprint("medicine_reminder", [("/medicine-reminder", "index")])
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
            [
                ("/login", "login"),
                ("/signup", "signup"),
                ("/logout", "logout"),
                ("/verify-email", "verify_email"),
            ],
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
        user_model_class.return_value.email_exists.assert_called_once_with(exclude_id=1)
        user_model_class.return_value.update_profile.assert_called_once_with(1)
        with self.client.session_transaction() as session:
            self.assertEqual(session["user_name"], "Asha Rai")
            self.assertEqual(session["user_email"], "asha@example.com")

    def test_changing_email_logs_out_and_sends_a_verification_code(self):
        self._log_in()
        with self.client.session_transaction() as session:
            session["user_email"] = "asha@example.com"

        with patch(
            "app.controllers.profile_controller.UserModel"
        ) as user_model_class, patch(
            "app.controllers.profile_controller.EmailVerificationModel"
        ) as verification_class, patch(
            "app.controllers.profile_controller.Mailer.send_verification_code"
        ) as send_code:
            user_model_class.return_value.email_exists.return_value = False
            verification_class.return_value.issue_code.return_value = "123456"

            response = self.client.post(
                "/profile",
                data={
                    "name": "Asha Rai",
                    "dob": "1998-04-12",
                    "email": "new-asha@example.com",
                    "phone": "+977 9812345678",
                    "address": "Lalitpur",
                    "allergies": "Penicillin",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/verify-email", response.headers["Location"])
        user_model_class.return_value.update_profile.assert_called_once_with(
            1, email_changed=True
        )
        verification_class.return_value.issue_code.assert_called_once_with(1)
        send_code.assert_called_once_with(
            "new-asha@example.com", "Asha Rai", "123456"
        )
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)
            self.assertEqual(session["pending_verify_user_id"], 1)
            self.assertEqual(session["pending_verify_email"], "new-asha@example.com")

    def test_email_change_still_requires_verification_when_delivery_fails(self):
        self._log_in()
        with self.client.session_transaction() as session:
            session["user_email"] = "asha@example.com"

        with patch(
            "app.controllers.profile_controller.UserModel"
        ) as user_model_class, patch(
            "app.controllers.profile_controller.EmailVerificationModel"
        ) as verification_class, patch(
            "app.controllers.profile_controller.Mailer.send_verification_code",
            side_effect=RuntimeError("smtp down"),
        ), self.assertLogs("medilink.auth", level="ERROR") as logs:
            user_model_class.return_value.email_exists.return_value = False
            verification_class.return_value.issue_code.return_value = "123456"

            response = self.client.post(
                "/profile",
                data={
                    "name": "Asha Rai",
                    "dob": "1998-04-12",
                    "email": "new-asha@example.com",
                    "phone": "+977 9812345678",
                    "address": "Lalitpur",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/verify-email", response.headers["Location"])
        self.assertIn(
            "Could not send profile email verification", "\n".join(logs.output)
        )
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)
            self.assertEqual(session["pending_verify_user_id"], 1)
            flashes = session.get("_flashes", [])
        self.assertTrue(
            any("could not send a verification code" in message for _, message in flashes)
        )

    def test_profile_rejects_invalid_values(self):
        self._log_in()

        with patch("app.controllers.profile_controller.UserModel") as user_model_class:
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

    def test_failed_profile_update_keeps_mfa_status(self):
        self._log_in()

        response = self.client.post(
            "/profile",
            data={
                "name": "Asha Rai",
                "dob": "1998-04-12",
                "email": "not-an-email",
                "phone": "+977 9812345678",
                "address": "Lalitpur",
                "mfa_enabled": "1",
            },
        )

        self.assertEqual(response.status_code, 400)
        html = response.get_data(as_text=True)
        self.assertIn('name="mfa_action" value="disable"', html)
        self.assertIn("mfa-status enabled", html)
        self.assertIn('name="mfa_enabled" value="1"', html)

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
        self.assertEqual(html.count('id="currentPassword"'), 1)
        self.assertIn('for="mfaCurrentPassword"', html)
        self.assertIn('id="mfaCurrentPassword"', html)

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

    def test_failed_password_change_keeps_mfa_status(self):
        self._log_in()
        record = dict(
            STORED_USER,
            password=generate_password_hash("OldPass123"),
            mfa_enabled=1,
        )
        self.controller.user_model.find_by_id = lambda user_id: record

        response = self.client.post(
            "/profile/password",
            data={
                "currentPassword": "WrongPass123",
                "newPassword": "NewPass456",
                "confirmPassword": "NewPass456",
            },
        )

        self.assertEqual(response.status_code, 400)
        html = response.get_data(as_text=True)
        self.assertIn('name="mfa_action" value="disable"', html)
        self.assertIn("mfa-status enabled", html)
        self.assertIn('name="mfa_enabled" value="1"', html)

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


PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"\x00" * 24
WEBP_BYTES = b"RIFF" + (16).to_bytes(4, "little") + b"WEBP" + b"VP8 " + b"\x00" * 8


class ProfilePhotoTests(unittest.TestCase):
    def setUp(self):
        self.app, self.controller = create_profile_app()
        self.controller.vault_model = MagicMock()
        self.controller.vault_model.health_profile_for_user.return_value = {}
        self.client = self.app.test_client()
        self.temp_dir = TemporaryDirectory()
        self.photo_dir = Path(self.temp_dir.name)
        self.dir_patch = patch("config.PROFILE_PHOTO_DIR", str(self.photo_dir))
        self.dir_patch.start()

    def tearDown(self):
        self.dir_patch.stop()
        self.temp_dir.cleanup()

    def _log_in(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

    def _payload(self, **overrides):
        payload = {
            "name": "Asha Rai",
            "dob": "1998-04-12",
            "email": "asha@example.com",
            "phone": "+977 9812345678",
            "address": "Lalitpur",
            "allergies": "Penicillin",
        }
        payload.update(overrides)
        return payload

    def _write_photo(self, name, data=PNG_BYTES):
        path = self.photo_dir / name
        path.write_bytes(data)
        return path

    def test_profile_form_supports_picture_upload(self):
        self._log_in()
        self.controller.user_model.find_by_id = lambda user_id: {
            **STORED_USER,
            "profile_photo": None,
        }

        response = self.client.get("/profile")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('enctype="multipart/form-data"', html)
        self.assertIn('type="file"', html)
        self.assertIn('name="profile_photo"', html)
        self.assertIn('accept="image/png,image/jpeg,image/webp"', html)
        self.assertIn("up to 2 MB", html)
        self.assertIn("profile.js", html)
        self.assertNotIn('name="remove_photo"', html)

    def test_profile_with_photo_shows_previews_and_remove_option(self):
        self._log_in()
        self._write_photo("current.png")
        self.controller.user_model.find_by_id = lambda user_id: {
            **STORED_USER,
            "profile_photo": "current.png",
        }

        response = self.client.get("/profile")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("/profile/photo?v=current.png", html)
        self.assertIn('name="remove_photo"', html)
        self.assertIn("account-avatar-image", html)
        self.assertIn("user-avatar--image", html)

    def test_valid_upload_stores_photo_and_replaces_old_one(self):
        self._log_in()
        self._write_photo("old.png")
        self._write_photo("current.png")

        with patch("app.controllers.profile_controller.UserModel") as user_model_class:
            user_model = user_model_class.return_value
            user_model.email_exists.return_value = False
            user_model.replace_profile_photo.return_value = "old.png"

            response = self.client.post(
                "/profile",
                data={
                    **self._payload(),
                    "profile_photo": (BytesIO(PNG_BYTES), "avatar.png"),
                },
                content_type="multipart/form-data",
            )

            self.assertEqual(response.status_code, 302)
            self.assertIn("/profile", response.headers["Location"])
            user_model.update_profile.assert_called_once_with(1)
            replace_args = user_model.replace_profile_photo.call_args.args
            self.assertEqual(replace_args[0], 1)
            stored_name = replace_args[1]
            self.assertTrue(stored_name.endswith(".png"))
            self.assertEqual((self.photo_dir / stored_name).read_bytes(), PNG_BYTES)
            self.assertFalse((self.photo_dir / "old.png").exists())

        with self.client.session_transaction() as session:
            self.assertEqual(session["user_photo"], stored_name)
            self.assertEqual(session["user_name"], "Asha Rai")

    def test_invalid_upload_is_rejected_without_saving_the_profile(self):
        self._log_in()

        with patch("app.controllers.profile_controller.UserModel") as user_model_class:
            user_model = user_model_class.return_value
            user_model.email_exists.return_value = False

            response = self.client.post(
                "/profile",
                data={
                    **self._payload(),
                    "profile_photo": (BytesIO(b"not an image"), "avatar.png"),
                },
                content_type="multipart/form-data",
            )

            self.assertEqual(response.status_code, 400)
            html = response.get_data(as_text=True)
            self.assertIn("That file is not a real JPG, PNG or WebP image.", html)
            user_model.update_profile.assert_not_called()
            user_model.replace_profile_photo.assert_not_called()

        self.assertEqual(list(self.photo_dir.iterdir()), [])

    def test_remove_photo_clears_database_file_and_session(self):
        self._log_in()
        old_path = self._write_photo("old.png")
        with self.client.session_transaction() as session:
            session["user_photo"] = "old.png"

        with patch("app.controllers.profile_controller.UserModel") as user_model_class:
            user_model = user_model_class.return_value
            user_model.email_exists.return_value = False
            user_model.replace_profile_photo.return_value = "old.png"

            response = self.client.post(
                "/profile",
                data=self._payload(remove_photo="1"),
            )

        self.assertEqual(response.status_code, 302)
        user_model.update_profile.assert_called_once_with(1)
        user_model.replace_profile_photo.assert_called_once_with(1, None)
        self.assertFalse(old_path.exists())
        with self.client.session_transaction() as session:
            self.assertNotIn("user_photo", session)

    def test_uploaded_photo_is_served_only_to_its_owner(self):
        self._write_photo("avatar.jpg", JPEG_BYTES)
        response = self.client.get("/profile/photo")
        self.assertEqual(response.status_code, 404)

        self._log_in()
        self.controller.user_model.find_by_id = lambda user_id: {
            **STORED_USER,
            "profile_photo": "avatar.jpg",
        }

        response = self.client.get("/profile/photo")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, JPEG_BYTES)
        self.assertEqual(response.mimetype, "image/jpeg")
        self.assertIn("private", response.headers["Cache-Control"])
        self.assertIn("no-cache", response.headers["Cache-Control"])

        response.close()

    def test_photo_route_returns_404_for_missing_photo(self):
        self._log_in()
        self.controller.user_model.find_by_id = lambda user_id: {
            **STORED_USER,
            "profile_photo": "missing.png",
        }

        response = self.client.get("/profile/photo")

        self.assertEqual(response.status_code, 404)

    def test_photo_validation_accepts_supported_image_formats(self):
        cases = [
            ("avatar.png", PNG_BYTES, "png"),
            ("avatar.jpg", JPEG_BYTES, "jpg"),
            ("avatar.jpeg", JPEG_BYTES, "jpg"),
            ("avatar.webp", WEBP_BYTES, "webp"),
        ]
        for filename, data, expected in cases:
            with self.subTest(filename=filename):
                upload = FileStorage(stream=BytesIO(data), filename=filename)
                content, extension = profile_photos.read_photo(upload)
                self.assertEqual(content, data)
                self.assertEqual(extension, expected)

    def test_photo_validation_rejects_bad_files(self):
        cases = [
            ("avatar.gif", PNG_BYTES, "Only JPG, PNG and WebP images are accepted."),
            ("avatar.png", JPEG_BYTES, "The file content does not match its extension."),
            ("avatar.png", b"plain text", "That file is not a real JPG, PNG or WebP image."),
            ("avatar.png", b"", "The uploaded image is empty."),
        ]
        for filename, data, message in cases:
            with self.subTest(filename=filename, size=len(data)):
                upload = FileStorage(stream=BytesIO(data), filename=filename)
                with self.assertRaises(UploadError) as caught:
                    profile_photos.read_photo(upload)
                self.assertEqual(str(caught.exception), message)

    def test_photo_validation_enforces_size_limit(self):
        upload = FileStorage(
            stream=BytesIO(PNG_BYTES + b"\x00" * (1024 * 1024)),
            filename="avatar.png",
        )
        with patch("config.PROFILE_PHOTO_MAX_UPLOAD_MB", 1):
            with self.assertRaises(UploadError) as caught:
                profile_photos.read_photo(upload)

        self.assertIn("MB or smaller", str(caught.exception))

    def test_photo_path_rejects_outside_and_missing_files(self):
        self._write_photo("inside.png")
        outside = self.photo_dir.parent / "outside-profile.png"
        outside.write_bytes(PNG_BYTES)
        try:
            self.assertIsNone(profile_photos.photo_path("../outside-profile.png"))
            self.assertIsNone(profile_photos.photo_path("missing.png"))
            self.assertIsNotNone(profile_photos.photo_path("inside.png"))
        finally:
            outside.unlink(missing_ok=True)

    def test_replace_profile_photo_model_returns_previous_name(self):
        calls = []

        class FakeDatabase:
            def fetch_one(self, query, params=None):
                calls.append(("fetch", query, params))
                return {"profile_photo": "old.png"}

            def execute(self, query, params=None):
                calls.append(("execute", query, params))

            def close(self):
                pass

        user = UserModel()
        with patch("app.models.user_model.Database", return_value=FakeDatabase()):
            previous = user.replace_profile_photo(7, "new.png")

        self.assertEqual(previous, "old.png")
        self.assertEqual(user.profile_photo, "new.png")
        self.assertEqual(calls[0], ("fetch", calls[0][1], (7,)))
        self.assertIn("SELECT profile_photo", calls[0][1])
        self.assertIn("UPDATE users SET profile_photo", calls[1][1])
        self.assertEqual(calls[1][2], ("new.png", 7))

    def test_from_db_reads_profile_photo(self):
        user = UserModel.from_db({**STORED_USER, "profile_photo": "photo.png"})

        self.assertEqual(user.profile_photo, "photo.png")


class ChangePasswordModelTests(unittest.TestCase):
    def test_change_password_stores_a_hash_not_the_plain_text(self):
        database = MagicMock()
        user = UserModel()
        with patch("app.models.user_model.Database", return_value=database):
            user.change_password(5, "NewPass456")

        sql, params = database.execute.call_args[0]
        self.assertIn("UPDATE users SET password", sql)
        stored_hash, user_id = params
        self.assertNotEqual(stored_hash, "NewPass456")
        self.assertTrue(check_password_hash(stored_hash, "NewPass456"))
        self.assertEqual(user_id, 5)
        database.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
