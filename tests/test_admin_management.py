import datetime
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Blueprint, Flask
from werkzeug.security import generate_password_hash

from app.extensions import csrf, limiter
from app.models.doctor_model import DoctorModel
from app.models.facility_model import FacilityModel
from app.models.feedback_model import FeedbackModel
from app.routes.admin_routes import AdminRoutes
from app.routes.pages_routes import PagesRoutes


ROOT = Path(__file__).resolve().parents[1]


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)
    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)
    return bp


def create_admin_management_app():
    app = Flask(
        "medilink-admin-management-tests",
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
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "auth",
            [
                ("/login", "login", "login"),
                ("/logout", "logout", "logout"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint("dashboard", [("/dashboard", "dashboard", "dashboard")])
    )

    admin_routes = AdminRoutes()
    admin_routes.register()
    app.register_blueprint(admin_routes.bp)
    return app


class AdminManagementAccessTests(unittest.TestCase):
    def setUp(self):
        self.app = create_admin_management_app()
        self.client = self.app.test_client()

    def _assert_admin_only(self, method, path):
        response = self.client.open(path, method=method)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

        with self.client.session_transaction() as session:
            session["user_id"] = 2
            session["role"] = "user"

        response = self.client.open(path, method=method)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/dashboard", response.headers["Location"])

        with self.client.session_transaction() as session:
            session.clear()

    def test_review_page_requires_admin_role(self):
        self._assert_admin_only("GET", "/admin/reviews")

    def test_admin_console_pages_require_admin_role(self):
        for path in (
            "/admin",
            "/admin/healthcare",
            "/admin/map",
            "/admin/users",
            "/admin/emergency",
            "/admin/profile",
        ):
            with self.subTest(path=path):
                self._assert_admin_only("GET", path)

    def test_admin_profile_update_requires_admin_role(self):
        for path in ("/admin/profile", "/admin/profile/password"):
            with self.subTest(path=path):
                self._assert_admin_only("POST", path)

    def test_admin_mutation_routes_require_admin_role(self):
        cases = [
            ("POST", "/admin/hospitals/save"),
            ("POST", "/admin/hospitals/delete"),
            ("POST", "/admin/doctors/save"),
            ("POST", "/admin/doctors/delete"),
            ("POST", "/admin/reviews/1/delete"),
            ("POST", "/admin/feedback/1/status"),
            ("POST", "/admin/feedback/1/delete"),
        ]
        for method, path in cases:
            with self.subTest(path=path):
                self._assert_admin_only(method, path)

    @patch("app.controllers.admin_controller.UserModel")
    def test_demoted_admin_session_is_denied_and_downgraded(self, user_model_class):
        user_model_class.return_value.find_by_id.return_value = {
            "id": 1,
            "name": "Safal Giri",
            "role": "user",
        }
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["role"] = "admin"
            session["user_name"] = "Safal Giri"

        with self.assertLogs("medilink.auth", level="WARNING") as captured:
            response = self.client.get("/admin/users")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/dashboard", response.headers["Location"])
        self.assertIn("admin_role_revoked", "\n".join(captured.output))
        with self.client.session_transaction() as session:
            self.assertEqual(session["role"], "user")

    @patch("app.controllers.admin_controller.UserModel")
    def test_deleted_admin_account_is_signed_out(self, user_model_class):
        user_model_class.return_value.find_by_id.return_value = None
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["role"] = "admin"
            session["user_name"] = "Safal Giri"

        with self.assertLogs("medilink.auth", level="WARNING") as captured:
            response = self.client.get("/admin/users")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])
        self.assertIn("admin_account_missing", "\n".join(captured.output))
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)


class AdminManagementPageTests(unittest.TestCase):
    def setUp(self):
        self.app = create_admin_management_app()
        self.client = self.app.test_client()
        self.user_model_patch = patch("app.controllers.admin_controller.UserModel")
        self.user_model_class = self.user_model_patch.start()
        self.user_model_class.return_value.find_by_id.return_value = {
            "id": 1,
            "name": "Safal Giri",
            "email": "admin@medilink.com",
            "role": "admin",
        }

    def tearDown(self):
        self.user_model_patch.stop()

    def _login_as_admin(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["role"] = "admin"
            session["user_name"] = "Safal Giri"

    def _facilities(self):
        return [
            {
                "id": "hospital-1",
                "name": "Bir Hospital",
                "type": "hospital",
                "typeLabel": "Hospital",
                "address": "Kantipath",
                "city": "Kathmandu",
                "phone": "01-4221119",
                "hours": "Open 24 hours",
            },
            {
                "id": "trauma-2",
                "name": "Bhaktapur Trauma Unit",
                "type": "trauma",
                "typeLabel": "Trauma Center",
                "address": "Durban Square",
                "city": "Bhaktapur",
                "phone": "01-6613000",
                "hours": "Open 24 hours",
            },
            {
                "id": "pharmacy-3",
                "name": "Everest Pharmacy",
                "type": "pharmacy",
                "typeLabel": "Pharmacy",
                "address": "Baneshwor",
                "city": "Kathmandu",
                "phone": "01-4111000",
                "hours": "Open daily",
            },
        ]

    def _doctor(self):
        return {
            "id": 5,
            "full_name": "Dr. Anita Sharma",
            "short_name": "A. Sharma",
            "specialty": "Cardiology",
            "hospital_name": "Bir Hospital",
            "qualification": "MD, DM",
            "experience_years": 10,
            "opd_fee_usd": 15,
            "available": True,
        }

    @patch("app.controllers.admin_controller.FeedbackModel")
    @patch("app.controllers.admin_controller.EmergencyContactModel")
    @patch("app.controllers.admin_controller.FacilityModel")
    @patch("app.controllers.admin_controller.DoctorModel")
    @patch("app.controllers.admin_controller.UserModel")
    def test_single_dashboard_contains_all_sections_and_legacy_urls_redirect(
        self,
        user_model_class,
        doctor_model_class,
        facility_model_class,
        contact_model_class,
        feedback_model_class,
    ):
        user_model_class.return_value.find_by_id.return_value = {
            "id": 1,
            "name": "Safal Giri",
            "role": "admin",
        }
        user_model_class.return_value.count_all.return_value = 1
        user_model_class.return_value.find_all.return_value = []
        facility_model_class.return_value.find_all_facilities.return_value = (
            self._facilities()
        )
        doctor_model_class.return_value.search.return_value = [self._doctor()]
        doctor_model_class.return_value.count_all.return_value = 1
        doctor_model_class.return_value.admin_reviews.return_value = []
        contact_model_class.return_value.find_all.return_value = []
        contact_model_class.return_value.count_all.return_value = 0
        feedback_model_class.STATUS_LABELS = {
            "new": "New",
            "reviewed": "Reviewed",
            "resolved": "Resolved",
        }
        feedback_model_class.return_value.find_all.return_value = []
        self._login_as_admin()

        response = self.client.get("/admin")

        self.assertEqual(response.status_code, 200)
        html = response.data.decode()
        for marker in (
            "Welcome to MediLink Administration!",
            "Recent User Registrations",
            'class="admin-sidebar"',
            'class="admin-topbar"',
            'href="/admin"',
            'href="/admin/healthcare"',
            'href="/admin/users"',
            'href="/admin/reviews"',
            'href="/admin/emergency"',
            'href="/admin/profile"',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, html)
        self.assertNotIn('data-admin-panel="healthcare"', html)
        self.assertNotIn("Manage Healthcare Information", html)

        pages = {
            "/admin/healthcare": "Manage Healthcare Information",
            "/admin/users": "Review registered MediLink accounts and roles.",
            "/admin/reviews": "Reviews &amp; Feedback Management",
            "/admin/emergency": "Emergency &amp; QR Management",
        }
        for path, heading in pages.items():
            with self.subTest(page=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                page_html = response.data.decode()
                self.assertIn(heading, page_html)
                self.assertIn('class="admin-sidebar"', page_html)

        redirects = {
            "/admin/hospitals": "/admin/healthcare",
            "/admin/hospitals?edit=hospital-1": "/admin/healthcare?edit=hospital-1",
            "/admin?tab=healthcare": "/admin/healthcare",
            "/admin?tab=healthcare&edit=hospital-1": "/admin/healthcare?edit=hospital-1",
            "/admin?tab=hospitals": "/admin/healthcare",
            "/admin?tab=users": "/admin/users",
            "/admin?tab=reviews": "/admin/reviews",
            "/admin?tab=emergency": "/admin/emergency",
        }
        for path, expected_location in redirects.items():
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 302)
                self.assertEqual(response.headers["Location"], expected_location)

    @patch("app.controllers.admin_controller.FacilityModel")
    @patch("app.controllers.admin_controller.DoctorModel")
    def test_hospitals_page_shows_management_forms_and_edit_state(
        self, doctor_model_class, facility_model_class
    ):
        facility_model_class.return_value.find_all_facilities.return_value = (
            self._facilities()
        )
        facility_model_class.return_value.admin_get_facility.return_value = {
            "kind": "facility",
            "record_key": "hospital-1",
            "name": "Bir Hospital",
            "facility_type": "hospital",
            "address": "Kantipath",
            "city": "Kathmandu",
            "phone": "01-4221119",
            "specialty": "General Emergency",
            "latitude": 27.704,
            "longitude": 85.314,
            "hours_badge": "Open 24 hours",
            "er_hours": "Open 24 hours",
            "services": "Emergency, ICU",
            "trauma_level": "",
            "trauma_capability": "unverified",
            "verification_status": "unverified",
            "emergency_available": False,
            "emergency_24_7": False,
            "source_url": "",
            "last_verified": "",
        }
        doctor_model_class.return_value.search.return_value = [self._doctor()]
        self._login_as_admin()

        response = self.client.get("/admin/healthcare?edit=hospital-1")

        self.assertEqual(response.status_code, 200)
        html = response.data.decode()
        facility_model_class.return_value.admin_get_facility.assert_called_once_with(
            "hospital-1"
        )
        doctor_model_class.return_value.search.assert_called_once_with("", "")
        for marker in (
            'action="/admin/hospitals/save"',
            'action="/admin/hospitals/delete"',
            'action="/admin/doctors/save"',
            'action="/admin/doctors/delete"',
            "Edit Bir Hospital",
            "Cancel Edit",
            "Save Changes",
            "Add Trauma Center",
            "Manage Healthcare Information",
            "Add Doctor",
            'href="/admin/healthcare?edit=hospital-1"',
            'href="/admin/healthcare?edit=trauma-2"',
            'href="/admin/healthcare?edit=pharmacy-3"',
            'href="/admin/healthcare?edit=doctor-5"',
            'value="Bir Hospital"',
            ">Emergency, ICU</textarea>",
            "Dr. Anita Sharma",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, html)
        self.assertIn('name="csrf_token"', html)

    @patch("app.controllers.admin_controller.FacilityModel")
    @patch("app.controllers.admin_controller.DoctorModel")
    def test_hospitals_page_prefills_doctor_editor(
        self, doctor_model_class, facility_model_class
    ):
        facility_model_class.return_value.find_all_facilities.return_value = (
            self._facilities()
        )
        doctor_model_class.return_value.search.return_value = [self._doctor()]
        doctor_model_class.return_value.admin_get.return_value = {
            "id": 5,
            "record_key": "doctor-5",
            "hospital_id": 1,
            "full_name": "Dr. Anita Sharma",
            "short_name": "A. Sharma",
            "specialty": "Cardiology",
            "qualification": "MD, DM",
            "experience_years": 10,
            "opd_fee_usd": 15,
            "opd_fee_npr": 2000,
            "clinic_hours": "Sun-Fri, 9 AM - 4 PM",
            "nmc_reg_no": "NMC-1",
            "license_no": "LIC-1",
            "languages": "Nepali, English",
            "bio": "Cardiologist at Bir Hospital.",
            "available": 1,
        }
        self._login_as_admin()

        response = self.client.get("/admin/healthcare?edit=doctor-5")

        self.assertEqual(response.status_code, 200)
        html = response.data.decode()
        doctor_model_class.return_value.admin_get.assert_called_once_with("doctor-5")
        self.assertIn("Edit Dr. Anita Sharma", html)
        self.assertIn('value="Dr. Anita Sharma"', html)
        self.assertIn('value="NMC-1"', html)
        self.assertIn(">Cardiologist at Bir Hospital.</textarea>", html)
        self.assertIn('name="available" value="1" checked', html)

    @patch("app.controllers.admin_controller.FeedbackModel")
    @patch("app.controllers.admin_controller.DoctorModel")
    def test_reviews_page_renders_submitted_reviews_and_feedback(
        self, doctor_model_class, feedback_model_class
    ):
        doctor_model_class.return_value.admin_reviews.return_value = [
            {
                "id": 7,
                "doctor_id": 5,
                "doctor_name": "Dr. Anita Sharma",
                "doctor_specialty": "Cardiology",
                "hospital_name": "Bir Hospital",
                "patient_name": "Bikash Thapa",
                "rating": 5,
                "comment": "Clear explanation and caring follow-up.",
                "created_at": datetime.datetime(2026, 12, 20, 11, 30),
            }
        ]
        feedback_model_class.STATUS_LABELS = {
            "new": "New",
            "reviewed": "Reviewed",
            "resolved": "Resolved",
        }
        feedback_model_class.return_value.find_all.return_value = [
            {
                "id": 4,
                "name": "Asha Rai",
                "email": "asha@example.com",
                "category": "Facility Update",
                "subject": "Phone number changed",
                "message": "The listed phone number needs an update.",
                "status": "new",
                "status_label": "New",
                "created_at": datetime.datetime(2026, 12, 21, 9, 15),
            }
        ]
        self._login_as_admin()

        response = self.client.get("/admin/reviews")

        self.assertEqual(response.status_code, 200)
        html = response.data.decode()
        self.assertRegex(html, r"Doctor Reviews</p>\s*<h2>1</h2>")
        self.assertRegex(html, r"Average Rating</p>\s*<h2>5\.0</h2>")
        self.assertRegex(html, r"Feedback Entries</p>\s*<h2>1</h2>")
        self.assertRegex(html, r"New Feedback</p>\s*<h2>1</h2>")
        for marker in (
            "Dr. Anita Sharma",
            "Bikash Thapa",
            "Clear explanation and caring follow-up.",
            "20 Dec 2026, 11:30",
            "Asha Rai",
            "asha@example.com",
            "Phone number changed",
            "The listed phone number needs an update.",
            'action="/admin/reviews/7/delete"',
            'action="/admin/feedback/4/status"',
            'action="/admin/feedback/4/delete"',
            'class="admin-nav-link active" aria-current="page"',
            "Reviews &amp; Feedback",
            "js/admin-portal.js",
            'class="admin-sidebar"',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, html)

    @patch("app.controllers.admin_controller.FacilityModel")
    def test_save_and_delete_facility_actions_call_model(self, facility_model_class):
        facility_model_class.return_value.admin_save_facility.return_value = (
            "hospital-12",
            None,
        )
        facility_model_class.return_value.admin_delete_facility.return_value = None
        self._login_as_admin()

        response = self.client.post(
            "/admin/hospitals/save",
            data={
                "form_kind": "facility",
                "record_key": "",
                "facility_type": "hospital",
                "name": "Test Hospital",
                "address": "Test Road",
                "city": "Kathmandu",
                "phone": "+977-01-5555555",
                "specialty": "General Medicine",
                "latitude": "27.7",
                "longitude": "85.3",
                "hours_badge": "Open 24 hours",
                "er_hours": "Open 24 hours",
                "services": "Emergency, Lab",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/healthcare", response.headers["Location"])
        facility_model_class.return_value.admin_save_facility.assert_called_once()
        record_key, data = (
            facility_model_class.return_value.admin_save_facility.call_args.args
        )
        self.assertEqual(record_key, "")
        self.assertEqual(data["name"], "Test Hospital")
        self.assertEqual(data["services"], "Emergency, Lab")
        self.assertNotIn("record_key", data)

        response = self.client.post(
            "/admin/hospitals/delete", data={"record_key": "hospital-12"}
        )
        self.assertEqual(response.status_code, 302)
        facility_model_class.return_value.admin_delete_facility.assert_called_once_with(
            "hospital-12"
        )

    @patch("app.controllers.admin_controller.DoctorModel")
    def test_save_and_delete_doctor_actions_call_model(self, doctor_model_class):
        doctor_model_class.return_value.admin_save_doctor.return_value = (
            "doctor-9",
            None,
        )
        doctor_model_class.return_value.admin_delete_doctor.return_value = None
        self._login_as_admin()

        response = self.client.post(
            "/admin/doctors/save",
            data={
                "record_key": "",
                "hospital_id": "3",
                "full_name": "Dr. Test Doctor",
                "short_name": "T. Doctor",
                "specialty": "Cardiology",
                "qualification": "MD",
                "experience_years": "4",
                "opd_fee_usd": "20",
                "opd_fee_npr": "2500",
                "clinic_hours": "Sun-Fri",
                "bio": "Cardiologist.",
                "available": "1",
            },
        )
        self.assertEqual(response.status_code, 302)
        doctor_model_class.return_value.admin_save_doctor.assert_called_once()
        record_key, data = (
            doctor_model_class.return_value.admin_save_doctor.call_args.args
        )
        self.assertEqual(record_key, "")
        self.assertEqual(data["full_name"], "Dr. Test Doctor")
        self.assertEqual(data["available"], 1)

        response = self.client.post(
            "/admin/doctors/delete", data={"record_key": "doctor-9"}
        )
        self.assertEqual(response.status_code, 302)
        doctor_model_class.return_value.admin_delete_doctor.assert_called_once_with(
            "doctor-9"
        )

    @patch("app.controllers.admin_controller.FeedbackModel")
    @patch("app.controllers.admin_controller.DoctorModel")
    def test_review_and_feedback_moderation_actions_call_models(
        self, doctor_model_class, feedback_model_class
    ):
        doctor_model_class.return_value.admin_delete_review.return_value = (True, None)
        feedback_model_class.return_value.update_status.return_value = None
        feedback_model_class.return_value.delete.return_value = None
        self._login_as_admin()

        response = self.client.post("/admin/reviews/7/delete")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/reviews", response.headers["Location"])
        doctor_model_class.return_value.admin_delete_review.assert_called_once_with(7)

        response = self.client.post(
            "/admin/feedback/4/status", data={"status": "resolved"}
        )
        self.assertEqual(response.status_code, 302)
        feedback_model_class.return_value.update_status.assert_called_once_with(
            4, "resolved"
        )

        response = self.client.post("/admin/feedback/4/delete")
        self.assertEqual(response.status_code, 302)
        feedback_model_class.return_value.delete.assert_called_once_with(4)


class AdminProfilePageTests(unittest.TestCase):
    def setUp(self):
        self.app = create_admin_management_app()
        self.client = self.app.test_client()

    def _login_as_admin(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["role"] = "admin"
            session["user_name"] = "Safal Giri"
            session["user_email"] = "admin@medilink.com"

    def _account(self):
        return {
            "id": 1,
            "name": "Safal Giri",
            "email": "admin@medilink.com",
            "password": generate_password_hash("Current1!"),
            "role": "admin",
            "created_at": datetime.datetime(2026, 1, 5, 9, 0),
        }

    @patch("app.controllers.admin_controller.UserModel")
    def test_admin_profile_page_renders_account_details_and_forms(
        self, user_model_class
    ):
        user_model_class.return_value.find_by_id.return_value = self._account()
        self._login_as_admin()

        response = self.client.get("/admin/profile")

        self.assertEqual(response.status_code, 200)
        html = response.data.decode()
        for marker in (
            "Admin Profile",
            "Safal Giri",
            "admin@medilink.com",
            "Administrator",
            "05 Jan 2026",
            'action="/admin/profile"',
            'action="/admin/profile/password"',
            "Profile details",
            "Change password",
            "Log out",
            'class="admin-nav-link active" aria-current="page"',
            'aria-current="page">',
            "Admin Profile",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, html)
        user_model_class.return_value.find_by_id.assert_called_once_with(1)

    @patch("app.controllers.admin_controller.UserModel")
    def test_admin_profile_update_saves_name_and_email(self, user_model_class):
        user_model_class.return_value.find_by_id.return_value = self._account()
        user_model_class.return_value.email_exists.return_value = False
        self._login_as_admin()

        response = self.client.post(
            "/admin/profile",
            data={"name": "Safal G. Admin", "email": "New.Admin@Medilink.com"},
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/admin/profile"))
        user_model_class.return_value.email_exists.assert_called_once_with(
            exclude_id=1
        )
        user_model_class.return_value.update_account.assert_called_once_with(
            1, "Safal G. Admin", "new.admin@medilink.com"
        )
        with self.client.session_transaction() as session:
            self.assertEqual(session["user_name"], "Safal G. Admin")
            self.assertEqual(session["user_email"], "new.admin@medilink.com")

    @patch("app.controllers.admin_controller.UserModel")
    def test_admin_profile_update_rejects_invalid_or_taken_email(
        self, user_model_class
    ):
        user_model_class.return_value.find_by_id.return_value = self._account()
        self._login_as_admin()

        response = self.client.post(
            "/admin/profile", data={"name": "", "email": "not-an-email"}
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Full name is required.", response.data.decode())
        self.assertIn("Enter a valid email address.", response.data.decode())
        user_model_class.return_value.update_account.assert_not_called()

        user_model_class.return_value.email_exists.return_value = True
        response = self.client.post(
            "/admin/profile",
            data={"name": "Safal Giri", "email": "taken@medilink.com"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn(
            "That email address is already associated with an account.",
            response.data.decode(),
        )
        user_model_class.return_value.update_account.assert_not_called()

    @patch("app.controllers.admin_controller.UserModel")
    def test_admin_password_change_requires_current_password(
        self, user_model_class
    ):
        user_model_class.return_value.find_by_id.return_value = self._account()
        self._login_as_admin()

        response = self.client.post(
            "/admin/profile/password",
            data={
                "current_password": "WrongPass1!",
                "new_password": "NewStrong1!",
                "confirm_password": "NewStrong1!",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/admin/profile"))
        user_model_class.return_value.update_password.assert_not_called()

    @patch("app.controllers.admin_controller.UserModel")
    def test_admin_password_change_validates_strength_and_confirmation(
        self, user_model_class
    ):
        user_model_class.return_value.find_by_id.return_value = self._account()
        self._login_as_admin()

        response = self.client.post(
            "/admin/profile/password",
            data={
                "current_password": "Current1!",
                "new_password": "weak",
                "confirm_password": "different",
            },
        )
        self.assertEqual(response.status_code, 302)
        user_model_class.return_value.update_password.assert_not_called()

        response = self.client.post(
            "/admin/profile/password",
            data={
                "current_password": "Current1!",
                "new_password": "NewStrong1!",
                "confirm_password": "NewStrong2!",
            },
        )
        self.assertEqual(response.status_code, 302)
        user_model_class.return_value.update_password.assert_not_called()

    @patch("app.controllers.admin_controller.UserModel")
    def test_admin_password_change_updates_password(self, user_model_class):
        user_model_class.return_value.find_by_id.return_value = self._account()
        self._login_as_admin()

        response = self.client.post(
            "/admin/profile/password",
            data={
                "current_password": "Current1!",
                "new_password": "NewStrong1!",
                "confirm_password": "NewStrong1!",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/admin/profile"))
        user_model_class.return_value.update_password.assert_called_once_with(
            1, "NewStrong1!"
        )


class _ScriptedDB:
    def __init__(self, fetch_one=None, fetch_all=None, execute=None):
        self._fetch_one = fetch_one or (lambda query, params: None)
        self._fetch_all = fetch_all or (lambda query, params: [])
        self._execute = execute or (lambda query, params: 1)
        self.calls = []
        self.closed = False

    def fetch_one(self, query, params=None):
        self.calls.append(("fetch_one", query, params))
        return self._fetch_one(query, params)

    def fetch_all(self, query, params=None):
        self.calls.append(("fetch_all", query, params))
        return self._fetch_all(query, params)

    def execute(self, query, params=None):
        self.calls.append(("execute", query, params))
        return self._execute(query, params)

    def close(self):
        self.closed = True


def _facility_data(**overrides):
    data = {
        "form_kind": "facility",
        "facility_type": "hospital",
        "name": "Test Hospital",
        "address": "Test Road",
        "city": "Kathmandu",
        "phone": "+977-01-5555555",
        "specialty": "General Medicine",
        "latitude": "27.7",
        "longitude": "85.3",
        "hours_badge": "Open 24 hours",
        "er_hours": "Open 24 hours",
        "services": "Emergency, Lab\nEmergency",
    }
    data.update(overrides)
    return data


class FacilityAdminModelTests(unittest.TestCase):
    def test_create_hospital_validates_and_serializes_services(self):
        def fetch_one(query, params):
            return None

        fake = _ScriptedDB(fetch_one=fetch_one, execute=lambda query, params: 42)
        with patch("app.models.facility_model.Database", return_value=fake):
            key, error = FacilityModel().admin_save_facility("", _facility_data())

        self.assertIsNone(error)
        self.assertEqual(key, "hospital-42")
        insert = [
            call for call in fake.calls if call[0] == "execute"
        ][0]
        self.assertIn("INSERT INTO hospitals", insert[1])
        self.assertEqual(len(insert[2]), 11)
        self.assertEqual(json.loads(insert[2][10]), ["Emergency", "Lab"])
        self.assertTrue(fake.closed)

    def test_create_hospital_rejects_duplicate_names(self):
        fake = _ScriptedDB(
            fetch_one=lambda query, params: {"id": 9}
            if "WHERE name" in query
            else None
        )
        with patch("app.models.facility_model.Database", return_value=fake):
            key, error = FacilityModel().admin_save_facility("", _facility_data())

        self.assertIsNone(key)
        self.assertEqual(error, "A facility with that name already exists.")
        self.assertFalse(any(call[0] == "execute" for call in fake.calls))

    def test_create_facility_requires_valid_coordinates(self):
        fake = _ScriptedDB()
        with patch("app.models.facility_model.Database", return_value=fake):
            key, error = FacilityModel().admin_save_facility(
                "", _facility_data(latitude="not-a-number")
            )
        self.assertIsNone(key)
        self.assertEqual(error, "Latitude and longitude must be valid numbers.")
        self.assertEqual(fake.calls, [])

    def test_update_trauma_center_uses_validated_values(self):
        def fetch_one(query, params):
            if "WHERE name" in query:
                return None
            if "FROM trauma_centers WHERE id" in query:
                return {"id": 9}
            return None

        fake = _ScriptedDB(fetch_one=fetch_one, execute=lambda query, params: 9)
        data = {
            "form_kind": "trauma",
            "name": "Test Trauma Center",
            "address": "Bhaktapur Road",
            "city": "Bhaktapur",
            "phone": "+977-01-6611111",
            "specialty": "Emergency",
            "latitude": "27.67",
            "longitude": "85.43",
            "hours_badge": "",
            "trauma_level": "General Emergency Trauma",
            "trauma_capability": "general_emergency_trauma",
            "verification_status": "verified",
            "emergency_available": "1",
            "emergency_24_7": "1",
            "source_url": "https://example.com/source",
            "last_verified": "2026-12-23",
        }
        with patch("app.models.facility_model.Database", return_value=fake):
            key, error = FacilityModel().admin_save_facility("trauma-9", data)

        self.assertIsNone(error)
        self.assertEqual(key, "trauma-9")
        update = [call for call in fake.calls if call[0] == "execute"][0]
        self.assertIn("UPDATE trauma_centers", update[1])
        self.assertIn("trauma_capability = %s", update[1])
        self.assertIn("Open 24 hours", update[2])
        self.assertIn("verified", update[2])

    def test_delete_facility_uses_correct_table(self):
        fake = _ScriptedDB(
            fetch_one=lambda query, params: {"id": 3}
            if "trauma_centers" in query
            else None,
            execute=lambda query, params: 1,
        )
        with patch("app.models.facility_model.Database", return_value=fake):
            error = FacilityModel().admin_delete_facility("trauma-3")

        self.assertIsNone(error)
        delete = [call for call in fake.calls if call[0] == "execute"][0]
        self.assertEqual(delete[1], "DELETE FROM trauma_centers WHERE id = %s")
        self.assertEqual(delete[2], (3,))

    def test_delete_facility_rejects_unknown_key(self):
        fake = _ScriptedDB()
        with patch("app.models.facility_model.Database", return_value=fake):
            error = FacilityModel().admin_delete_facility("invalid")
        self.assertEqual(error, "Invalid facility record.")
        self.assertEqual(fake.calls, [])


class DoctorAdminModelTests(unittest.TestCase):
    def test_admin_save_doctor_creates_profile_with_defaults(self):
        def fetch_one(query, params):
            if "FROM hospitals WHERE id" in query:
                return {"id": 3, "name": "Bir Hospital"}
            return None

        fake = _ScriptedDB(fetch_one=fetch_one, execute=lambda query, params: 88)
        data = {
            "hospital_id": "3",
            "full_name": "Dr. Test Doctor",
            "short_name": "",
            "specialty": "Cardiology",
            "qualification": "",
            "experience_years": "4",
            "opd_fee_usd": "20",
            "opd_fee_npr": "2500",
            "clinic_hours": "",
            "bio": "",
            "available": 1,
        }
        with patch("app.models.doctor_model.Database", return_value=fake):
            key, error = DoctorModel().admin_save_doctor("", data)

        self.assertIsNone(error)
        self.assertEqual(key, "doctor-88")
        insert = [call for call in fake.calls if call[0] == "execute"][0]
        self.assertIn("INSERT INTO doctors", insert[1])
        self.assertIn("Dr. Test Doctor", insert[2])
        self.assertIn("Pending verification", insert[2])
        self.assertIn("/static/images/doctors/default-doctor.svg", insert[2])
        self.assertIn("4 years experience", insert[2])

    def test_admin_delete_review_refreshes_doctor_rating(self):
        def fetch_one(query, params):
            if "FROM doctor_reviews WHERE id" in query:
                return {"id": 7, "doctor_id": 5}
            if "AVG(rating)" in query:
                return {"total": 2, "average": 4.5}
            return None

        fake = _ScriptedDB(fetch_one=fetch_one, execute=lambda query, params: 1)
        with patch("app.models.doctor_model.Database", return_value=fake):
            deleted, error = DoctorModel().admin_delete_review(7)

        self.assertTrue(deleted)
        self.assertIsNone(error)
        writes = [call for call in fake.calls if call[0] == "execute"]
        self.assertEqual(len(writes), 2)
        self.assertIn("DELETE FROM doctor_reviews", writes[0][1])
        self.assertEqual(writes[0][2], (7,))
        self.assertEqual(writes[1][2], (2, 4.5, 5))

    def test_admin_delete_doctor_rejects_unknown_record(self):
        fake = _ScriptedDB(fetch_one=lambda query, params: None)
        with patch("app.models.doctor_model.Database", return_value=fake):
            error = DoctorModel().admin_delete_doctor("bad")
        self.assertEqual(error, "Invalid doctor record.")
        self.assertEqual(fake.calls, [])


class FeedbackModelTests(unittest.TestCase):
    def test_create_feedback_validates_short_message_before_db(self):
        with patch("app.models.feedback_model.Database") as database_class:
            feedback_id, error = FeedbackModel().create(
                1, "Asha Rai", "asha@example.com", "General", "Hello", "Hey"
            )
        self.assertIsNone(feedback_id)
        self.assertEqual(
            error, "Please write a short message for the MediLink team."
        )
        database_class.assert_not_called()

    def test_create_feedback_inserts_new_row(self):
        fake = _ScriptedDB(execute=lambda query, params: 12)
        with patch("app.models.feedback_model.Database", return_value=fake):
            feedback_id, error = FeedbackModel().create(
                2,
                "Asha Rai",
                "asha@example.com",
                "Facility Update",
                "Phone changed",
                "Please update the listed phone number.",
            )
        self.assertIsNone(error)
        self.assertEqual(feedback_id, 12)
        insert = [call for call in fake.calls if call[0] == "execute"][0]
        self.assertIn("INSERT INTO feedback", insert[1])
        self.assertEqual(insert[2][0], 2)
        self.assertEqual(insert[2][3], "Facility Update")
        self.assertTrue(fake.closed)

    def test_find_all_normalizes_status_labels(self):
        rows = [
            {
                "id": 1,
                "name": "Asha Rai",
                "email": "",
                "category": "General",
                "subject": "Hello",
                "message": "A message",
                "status": "mystery",
                "created_at": None,
            },
            {
                "id": 2,
                "name": "Bikash Thapa",
                "email": "",
                "category": "Other",
                "subject": "Done",
                "message": "Resolved message",
                "status": "resolved",
                "created_at": None,
            },
        ]
        fake = _ScriptedDB(fetch_all=lambda query, params: rows)
        with patch("app.models.feedback_model.Database", return_value=fake):
            feedback = FeedbackModel().find_all()
        self.assertEqual(feedback[0]["status"], "new")
        self.assertEqual(feedback[0]["status_label"], "New")
        self.assertEqual(feedback[1]["status_label"], "Resolved")

    def test_update_status_rejects_invalid_status(self):
        fake = _ScriptedDB()
        with patch("app.models.feedback_model.Database", return_value=fake):
            error = FeedbackModel().update_status(4, "archived")
        self.assertEqual(error, "Choose a valid feedback status.")
        self.assertEqual(fake.calls, [])

    def test_update_status_and_delete_require_existing_row(self):
        fake = _ScriptedDB(
            fetch_one=lambda query, params: {"id": 4},
            execute=lambda query, params: 1,
        )
        with patch("app.models.feedback_model.Database", return_value=fake):
            error = FeedbackModel().update_status(4, "reviewed")
        self.assertIsNone(error)
        update = [call for call in fake.calls if call[0] == "execute"][0]
        self.assertIn("UPDATE feedback SET status", update[1])
        self.assertEqual(update[2], ("reviewed", 4))

        missing = _ScriptedDB(fetch_one=lambda query, params: None)
        with patch("app.models.feedback_model.Database", return_value=missing):
            self.assertEqual(
                FeedbackModel().update_status(4, "resolved"),
                "Feedback entry not found.",
            )
            self.assertEqual(
                FeedbackModel().delete(4), "Feedback entry not found."
            )


class PublicFeedbackSubmissionTests(unittest.TestCase):
    def setUp(self):
        app = Flask(
            "medilink-feedback-submit-tests",
            template_folder=str(ROOT / "app" / "templates"),
            static_folder=str(ROOT / "app" / "static"),
        )
        app.secret_key = "test-secret"
        app.config["WTF_CSRF_ENABLED"] = False
        app.config["RATELIMIT_ENABLED"] = False
        csrf.init_app(app)
        limiter.init_app(app)
        pages_routes = PagesRoutes()
        pages_routes.register()
        app.register_blueprint(pages_routes.bp)
        self.app = app
        self.client = app.test_client()

    @patch("app.controllers.pages_controller.FeedbackModel")
    def test_submit_feedback_uses_session_identity_and_redirects(
        self, feedback_model_class
    ):
        feedback_model_class.return_value.create.return_value = (6, None)
        with self.client.session_transaction() as session:
            session["user_id"] = 2
            session["user_name"] = "Asha Rai"
            session["user_email"] = "asha@example.com"

        response = self.client.post(
            "/feedback",
            data={
                "name": "",
                "email": "",
                "category": "Facility Update",
                "subject": "Phone changed",
                "message": "Please update the listed phone number.",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/about#contact", response.headers["Location"])
        feedback_model_class.return_value.create.assert_called_once_with(
            2,
            "Asha Rai",
            "asha@example.com",
            "Facility Update",
            "Phone changed",
            "Please update the listed phone number.",
        )

    def test_about_template_contains_feedback_form(self):
        template = (ROOT / "app" / "templates" / "about.html").read_text(
            encoding="utf-8"
        )
        self.assertIn("url_for('pages.submit_feedback')", template)
        self.assertIn('name="csrf_token"', template)
        self.assertIn('name="message"', template)


if __name__ == "__main__":
    unittest.main()
