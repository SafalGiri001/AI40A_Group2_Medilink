import unittest
import pymysql
from datetime import datetime as real_datetime
from datetime import timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from unittest.mock import patch
from app.routes.doctor_routes import DoctorRoutes

from flask import Blueprint, Flask

import config
from app.extensions import csrf, limiter
from app import add_security_headers, too_many_requests
from app.routes.admin_routes import AdminRoutes
from app.routes.auth_routes import AuthRoutes
from app.routes.dashboard_routes import DashboardRoutes
from app.routes.emergency_routes import EmergencyRoutes


ROOT = Path(__file__).resolve().parents[1]


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)

    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)

    return bp


def create_owned_routes_app():
    app = Flask(
        "medilink-owned-tests",
        template_folder=str(ROOT / "app" / "templates"),
        static_folder=str(ROOT / "app" / "static"),
    )
    app.secret_key = "test-secret"
    app.config["WTF_CSRF_ENABLED"] = False
    app.config["RATELIMIT_ENABLED"] = False
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(
        days=config.REMEMBER_SESSION_DAYS
    )
    app.config["SESSION_REFRESH_EACH_REQUEST"] = True
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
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
                ("/first-aid", "first_aid", "first_aid"),
            ],
        )
    )
    doctor_routes = DoctorRoutes()
    doctor_routes.register()
    app.register_blueprint(doctor_routes.bp)

    app.register_blueprint(_stub_blueprint("map", [("/map", "facility_map", "map"), ("/hospitalsearch", "hospital_search", "hospitalsearch")]))
    app.register_blueprint(
        _stub_blueprint(
            "hospital",
            [
                ("/hospitalprofile/<hospital_id>", "profile_by_id", "hospital"),
                (
                    "/hospitalprofile/trauma/<int:trauma_id>",
                    "profile_trauma",
                    "hospital-trauma",
                ),
            ],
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
    app.register_blueprint(_stub_blueprint("vault", [("/vault", "vault", "vault")]))
    app.register_blueprint(
        _stub_blueprint(
            "prescription_records",
            [("/prescriptions", "dashboard", "prescriptions")],
        )
    )

    app.register_blueprint(
        _stub_blueprint(
            "health_history",
            [("/health-history", "index", "health-history")],
        )
    )

    auth_routes = AuthRoutes()
    auth_routes.register()
    app.register_blueprint(auth_routes.bp)

    dashboard_routes = DashboardRoutes()
    dashboard_routes.register()
    app.register_blueprint(dashboard_routes.bp)

    admin_routes = AdminRoutes()
    admin_routes.register()
    app.register_blueprint(admin_routes.bp)

    emergency_routes = EmergencyRoutes()
    emergency_routes.register()
    app.register_blueprint(emergency_routes.bp)

    return app, auth_routes.controller


class OwnedRouteTests(unittest.TestCase):
    def setUp(self):
        self.app, self.auth_controller = create_owned_routes_app()
        self.client = self.app.test_client()

    def test_dashboard_requires_login(self):
        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_dashboard_uses_time_of_day_greeting_and_real_links(self):
        cases = [
            (real_datetime(2026, 12, 14, 9, 0), "Good morning"),
            (real_datetime(2026, 12, 14, 14, 0), "Good afternoon"),
            (real_datetime(2026, 12, 14, 20, 0), "Good evening"),
        ]

        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

        for now, expected_greeting in cases:
            with self.subTest(greeting=expected_greeting):
                with patch("app.controllers.dashboard_controller.datetime") as dt, patch(
                    "app.controllers.dashboard_controller.VaultModel.records_for_user",
                    return_value=[],
                ), patch(
                    "app.controllers.dashboard_controller.PrescriptionModel.active_for_user",
                    return_value=[],
                ), patch(
                    "app.controllers.dashboard_controller.DoctorModel.appointments_for",
                    return_value=[],
                ):
                    dt.now.return_value = now
                    response = self.client.get("/dashboard")

                self.assertEqual(response.status_code, 200)
                self.assertIn(f"{expected_greeting}, Asha Rai".encode(), response.data)
                self.assertNotIn(b'href="#"', response.data)

    def test_dashboard_renders_user_reports_prescriptions_and_appointments(self):
        upcoming_date = (real_datetime.now().date() + timedelta(days=3)).isoformat()
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

        with patch(
            "app.controllers.dashboard_controller.VaultModel.records_for_user",
            return_value=[
                {
                    "id": 1,
                    "title": "Blood test report",
                    "record_type": "Laboratory report",
                    "facility": "City Care Hospital",
                    "record_date": "2025-08-12",
                    "ocr_status": "indexed",
                }
            ],
        ), patch(
            "app.controllers.dashboard_controller.PrescriptionModel.active_for_user",
            return_value=[
                {
                    "id": 1,
                    "medicine_name": "Atorvastatin",
                    "dosage": "10 mg",
                    "frequency": "Once daily at night",
                    "prescribed_by": "Dr. Aarav Shrestha",
                    "prescribed_date": "2025-08-12",
                    "status": "active",
                }
            ],
        ), patch(
            "app.controllers.dashboard_controller.DoctorModel.appointments_for",
            return_value=[
                {
                    "id": 1,
                    "appointment_date": upcoming_date,
                    "appointment_time": "09:00 AM",
                    "consultation_type": "OPD Consultation",
                    "doctor_name": "Dr. Sunita Maharjan",
                    "hospital_name": "City General Hospital",
                    "status": "Confirmed",
                }
            ],
        ):
            response = self.client.get("/dashboard")

        html = response.data.decode()
        self.assertEqual(response.status_code, 200)
        self.assertIn("Blood test report", html)
        self.assertIn("Atorvastatin", html)
        self.assertIn("Dr. Sunita Maharjan", html)
        self.assertIn("City General Hospital", html)
        self.assertIn("12 Aug 2025", html)
        self.assertIn("Next:", html)
        self.assertNotIn("not available yet", html)
        self.assertNotIn('href="#"', html)

    def test_login_respects_remember_me_checkbox(self):
        user = {
            "id": 3,
            "name": "Asha Rai",
            "email": "asha@example.com",
            "password": "hashed",
            "role": "user",
        }
        self.auth_controller.user_model.find_by = lambda field, value: user

        with patch(
            "app.controllers.auth_controller.check_password_hash", return_value=True
        ):
            response = self.client.post(
                "/login",
                data={
                    "email": "asha@example.com",
                    "password": "Secret123",
                    "remember": "on",
                },
            )

        self.assertEqual(response.status_code, 302)
        cookie = self._session_cookie(response)
        expires = self._cookie_expiry(cookie)
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Lax", cookie)
        self.assertIsNotNone(expires)
        remaining = expires - real_datetime.now(expires.tzinfo)
        self.assertGreater(remaining, timedelta(days=config.REMEMBER_SESSION_DAYS - 1))
        with self.client.session_transaction() as session:
            self.assertTrue(session.permanent)
            self.assertEqual(session["user_id"], 3)

        self.client.post("/logout")
        with patch(
            "app.controllers.auth_controller.check_password_hash", return_value=True
        ):
            response = self.client.post(
                "/login",
                data={"email": "asha@example.com", "password": "Secret123"},
            )

        self.assertEqual(response.status_code, 302)
        cookie = self._session_cookie(response)
        self.assertIsNotNone(cookie)
        self.assertNotIn("Expires=", cookie)
        with self.client.session_transaction() as session:
            self.assertFalse(session.permanent)

    @staticmethod
    def _session_cookie(response):
        for header in response.headers.getlist("Set-Cookie"):
            if header.startswith("session="):
                return header
        return None

    @staticmethod
    def _cookie_expiry(cookie):
        for part in cookie.split(";"):
            part = part.strip()
            if part.startswith("Expires="):
                return parsedate_to_datetime(part[len("Expires="):])
        return None

    def test_api_register_requires_terms(self):
        with patch("app.controllers.auth_controller.UserModel") as user_model_class:
            response = self.client.post(
                "/api/register",
                json={
                    "fullName": "Asha Rai",
                    "email": "asha@example.com",
                    "password": "Secret123",
                    "confirmPassword": "Secret123",
                },
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("terms", response.get_json()["errors"])
        user_model_class.assert_not_called()

    def test_api_register_rejects_a_string_false_terms_value(self):
        with patch("app.controllers.auth_controller.UserModel") as user_model_class:
            response = self.client.post(
                "/api/register",
                json={
                    "fullName": "Asha Rai",
                    "email": "asha@example.com",
                    "password": "Secret123",
                    "confirmPassword": "Secret123",
                    "terms": "false",
                },
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("terms", response.get_json()["errors"])
        user_model_class.assert_not_called()

    def test_api_register_accepts_a_string_true_terms_value(self):
        with patch("app.controllers.auth_controller.UserModel") as user_model_class:
            user_model_class.return_value.email_exists.return_value = False

            response = self.client.post(
                "/api/register",
                json={
                    "fullName": "Asha Rai",
                    "email": "asha@example.com",
                    "password": "Secret123",
                    "confirmPassword": "Secret123",
                    "terms": "true",
                },
            )

        self.assertEqual(response.status_code, 201)
        user_model_class.return_value.save.assert_called_once_with()

    def test_api_register_creates_user_when_terms_accepted(self):
        with patch("app.controllers.auth_controller.UserModel") as user_model_class:
            user_model_class.return_value.email_exists.return_value = False

            response = self.client.post(
                "/api/register",
                json={
                    "fullName": "Asha Rai",
                    "email": "asha@example.com",
                    "password": "Secret123",
                    "confirmPassword": "Secret123",
                    "terms": True,
                },
            )

        self.assertEqual(response.status_code, 201)
        user_model_class.return_value.save.assert_called_once_with()

    def test_api_register_rejects_overlong_fields(self):
        cases = [
            ("fullName", "A" * 101, "fullName"),
            ("email", f"{'a' * 95}@example.com", "email"),
        ]
        for field, value, error_key in cases:
            with self.subTest(field=field):
                payload = {
                    "fullName": "Asha Rai",
                    "email": "asha@example.com",
                    "password": "Secret123",
                    "confirmPassword": "Secret123",
                    "terms": True,
                }
                payload[field] = value
                with patch(
                    "app.controllers.auth_controller.UserModel"
                ) as user_model_class:
                    response = self.client.post("/api/register", json=payload)

                self.assertEqual(response.status_code, 400)
                self.assertIn(error_key, response.get_json()["errors"])
                user_model_class.assert_not_called()

    def test_signup_rejects_overlong_fields(self):
        response = self.client.post(
            "/signup",
            data={
                "fullName": "A" * 101,
                "email": "asha@example.com",
                "password": "Secret123",
                "confirmPassword": "Secret123",
                "terms": "on",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("Full name must be 100 characters or fewer.", response.get_data(as_text=True))

    def test_logout_requires_post_and_clears_the_session(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 3

        response = self.client.get("/logout")

        self.assertEqual(response.status_code, 405)
        with self.client.session_transaction() as session:
            self.assertEqual(session["user_id"], 3)

        response = self.client.post("/logout")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])
        with self.client.session_transaction() as session:
            self.assertNotIn("user_id", session)

    def test_security_headers_are_added_to_responses(self):
        response = self.client.get("/")

        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(
            response.headers["Referrer-Policy"], "strict-origin-when-cross-origin"
        )
        policy = response.headers["Content-Security-Policy"]
        self.assertIn("default-src 'self'", policy)
        self.assertIn("frame-ancestors 'none'", policy)
        self.assertIn("object-src 'none'", policy)

    def test_rate_limit_handler_returns_json_for_api_requests(self):
        with self.app.test_request_context(
            "/api/register",
            method="POST",
            headers={"Accept": "application/json"},
        ):
            response, status = too_many_requests(None)

        self.assertEqual(status, 429)
        self.assertIn("rate_limit", response.get_json()["errors"])

    def test_rate_limit_handler_keeps_login_page_for_browser_posts(self):
        with self.app.test_request_context("/login", method="POST"):
            response, status = too_many_requests(None)

        self.assertEqual(status, 429)
        html = (
            response
            if isinstance(response, str)
            else response.get_data(as_text=True)
        )
        self.assertIn("Too many login attempts", html)

    def test_demo_auth_pages_are_marked_demo_only(self):
        for path in (
            "/forgot-password",
            "/mfa",
            "/reset-code",
            "/reset-password",
        ):
            with self.subTest(path=path):
                response = self.client.get(path)

                self.assertEqual(response.status_code, 200)
                self.assertIn(b"Demo only", response.data)

    def test_admin_requires_admin_role(self):
        response = self.client.get("/admin")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

        with self.client.session_transaction() as session:
            session["user_id"] = 2
            session["role"] = "user"

        response = self.client.get("/admin")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/dashboard", response.headers["Location"])

    @patch("app.controllers.admin_controller.FacilityModel")
    @patch("app.controllers.admin_controller.EmergencyContactModel")
    @patch("app.controllers.admin_controller.DoctorModel")
    @patch("app.controllers.admin_controller.UserModel")
    def test_admin_portal_renders_real_stats_and_registrations(
        self,
        user_model_class,
        doctor_model_class,
        contact_model_class,
        facility_model_class,
    ):
        user_model_class.return_value.count_all.return_value = 3
        user_model_class.return_value.find_all.return_value = [
            {
                "name": "Asha Rai",
                "email": "asha@example.com",
                "role": "admin",
                "created_at": None,
            }
        ]
        doctor_model_class.return_value.count_all.return_value = 7
        contact_model_class.return_value.count_all.return_value = 4
        facility_model_class.return_value.find_all_facilities.return_value = [
            {"type": "hospital"},
            {"type": "hospital"},
            {"type": "trauma"},
            {"type": "pharmacy"},
        ]

        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["role"] = "admin"

        response = self.client.get("/admin")

        self.assertEqual(response.status_code, 200)
        html = response.data.decode()
        self.assertRegex(html, r"Total Users</p>\s*<h2>3</h2>")
        self.assertRegex(html, r"Hospitals</p>\s*<h2>2</h2>")
        self.assertRegex(html, r"Doctors</p>\s*<h2>7</h2>")
        self.assertIn("Asha Rai", html)
        self.assertIn('status-badge status-admin', html)
        self.assertNotIn('<span class="active">', html)
        self.assertIn("Monthly activity tracking is not available yet.", html)
        self.assertIn('class="overview-bars"', html)
        self.assertIn("<progress", html)
        self.assertNotIn("2,480", html)
        self.assertNotIn("Aarav Sharma", html)

    @patch("app.controllers.emergency_controller.FacilityModel.get_all")
    def test_emergency_finder_reflects_active_sort_label(self, get_all):
        get_all.return_value = []

        response = self.client.get("/emergencyfinder?sort=name")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Sorted by name (A\u2013Z)", response.get_data(as_text=True))

        response = self.client.get("/emergencyfinder")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Sorted by distance", response.get_data(as_text=True))

    @patch("app.controllers.emergency_controller.FacilityModel.get_all")
    def test_emergency_finder_shows_the_selected_facility_detail(self, get_all):
        get_all.return_value = [
            {
                "hospital_id": 11,
                "num": 1,
                "radio_id": "facility-11",
                "detail_id": "detail-11",
                "name": "Norvic Hospital",
                "facility_type": "Hospital",
                "address": "Thapathali, Kathmandu",
                "tags": "Emergency, Surgery",
                "entrance": "Main gate",
                "hours_badge": "Open 24 hours",
                "services": ["Emergency care"],
                "distance_km": 1.2,
                "drive_mins": 4,
            },
            {
                "hospital_id": 12,
                "num": 2,
                "radio_id": "facility-12",
                "detail_id": "detail-12",
                "name": "Patan Hospital",
                "facility_type": "Hospital",
                "address": "Lagankhel, Lalitpur",
                "tags": "Emergency",
                "entrance": "Emergency gate",
                "hours_badge": "Open 24 hours",
                "services": ["Emergency care"],
                "distance_km": 3.4,
                "drive_mins": 10,
            },
        ]

        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

        response = self.client.get("/emergencyfinder")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)

        self.assertIn('data-detail-target="detail-11"', html)
        self.assertIn('data-detail-target="detail-12"', html)
        self.assertRegex(
            html,
            r'<article class="card detail is-active" id="detail-11" '
            r'data-detail-id="detail-11">',
        )
        self.assertRegex(
            html,
            r'<article class="card detail" id="detail-12" '
            r'data-detail-id="detail-12">',
        )
        self.assertIn("js/emergency-finder.js", html)
        self.assertRegex(
            html,
            r'<a href="/emergency-support" class="menu-link menu-link-emergency active" aria-current="page"',
        )
        self.assertNotRegex(html, r'<a href="/map" class="menu-link active"')

    @patch("app.controllers.emergency_controller.FacilityModel.get_all")
    def test_emergency_finder_links_trauma_centers_and_keeps_247_open(self, get_all):
        get_all.return_value = [
            {
                "id": "trauma-53",
                "hospital_id": None,
                "trauma_id": 53,
                "num": 1,
                "radio_id": "facility-trauma-53",
                "detail_id": "detail-trauma-53",
                "name": "Bir Trauma Unit",
                "facility_type": "Trauma Center",
                "address": "Mahaboudha, Kathmandu",
                "tags": "Hospital · Trauma Center · Verified",
                "entrance": "Emergency department",
                "hours_badge": "Emergency hours",
                "services": ["General Emergency Trauma", "24/7 Emergency Care"],
                "distance_km": 0.8,
                "drive_mins": 2,
                "is_trauma": True,
                "emergency_24_7": True,
            }
        ]

        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

        response = self.client.get("/emergencyfinder")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)

        self.assertIn('data-detail-target="detail-trauma-53"', html)
        self.assertIn('href="/hospitalprofile/trauma/53"', html)
        self.assertIn("View trauma center profile", html)
        self.assertIn("Open now", html)
        self.assertIn("1 of 1 facility open now", html)

    def test_doctor_routes_require_login(self):
        for path in ("/doctors", "/find-hospital", "/doctors/1"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 302)
                self.assertIn("/login", response.headers["Location"])

        api_cases = [
            ("GET", "/api/doctors/search"),
            ("GET", "/api/doctors/1"),
            ("GET", "/api/appointments"),
            ("POST", "/api/appointments"),
            ("POST", "/api/doctors/1/reviews"),
        ]
        for method, path in api_cases:
            with self.subTest(method=method, path=path):
                response = self.client.open(path, method=method)
                self.assertEqual(response.status_code, 401)


    def test_api_register_rejects_null_and_non_text_fields(self):
        base = {
            "fullName": "Asha Rai",
            "email": "asha@example.com",
            "password": "Secret123",
            "confirmPassword": "Secret123",
            "terms": True,
        }
        cases = (
            ("fullName", None, "fullName"),
            ("fullName", 123, "fullName"),
            ("email", ["asha@example.com"], "email"),
            ("password", None, "password"),
            ("confirmPassword", 99, "confirmPassword"),
        )
        for field, value, error_key in cases:
            with self.subTest(field=field, value=value):
                payload = dict(base)
                payload[field] = value
                with patch(
                    "app.controllers.auth_controller.UserModel"
                ) as user_model_class:
                    response = self.client.post("/api/register", json=payload)

                self.assertEqual(response.status_code, 400)
                self.assertIn(error_key, response.get_json()["errors"])
                user_model_class.assert_not_called()

    def test_signup_and_api_register_return_conflict_on_email_race(self):
        with patch("app.controllers.auth_controller.UserModel") as user_model_class:
            user_model_class.return_value.email_exists.return_value = False
            user_model_class.return_value.save.side_effect = pymysql.err.IntegrityError(
                1062, "Duplicate entry"
            )
            response = self.client.post(
                "/signup",
                data={
                    "fullName": "Asha Rai",
                    "email": "asha@example.com",
                    "password": "Secret123",
                    "confirmPassword": "Secret123",
                    "terms": "on",
                },
            )

        self.assertEqual(response.status_code, 409)
        self.assertIn(
            "An account with this email already exists.",
            response.get_data(as_text=True),
        )

        with patch("app.controllers.auth_controller.UserModel") as user_model_class:
            user_model_class.return_value.email_exists.return_value = False
            user_model_class.return_value.save.side_effect = pymysql.err.IntegrityError(
                1062, "Duplicate entry"
            )
            response = self.client.post(
                "/api/register",
                json={
                    "fullName": "Asha Rai",
                    "email": "asha@example.com",
                    "password": "Secret123",
                    "confirmPassword": "Secret123",
                    "terms": True,
                },
            )

        self.assertEqual(response.status_code, 409)
        self.assertIn("email", response.get_json()["errors"])

    @patch("app.controllers.emergency_controller.FacilityModel.get_all")
    def test_emergency_finder_clamps_invalid_coordinates(self, get_all):
        get_all.return_value = []

        response = self.client.get("/emergencyfinder?lat=999&lng=-999")

        self.assertEqual(response.status_code, 200)
        self.assertAlmostEqual(get_all.call_args.kwargs["latitude"], 27.7172)
        self.assertAlmostEqual(get_all.call_args.kwargs["longitude"], 85.3240)


class EmergencyFinderAssetTests(unittest.TestCase):
    def test_detail_panel_and_profile_link_layout_rules(self):
        script = (ROOT / "app" / "static" / "js" / "emergency-finder.js").read_text(
            encoding="utf-8"
        )
        styles = (
            ROOT / "app" / "static" / "css" / "emergency-finder.css"
        ).read_text(encoding="utf-8")

        self.assertIn("dataset.detailTarget", script)
        self.assertIn("dataset.detailId", script)
        self.assertIn('classList.toggle("is-active"', script)
        self.assertIn(".detail.is-active", styles)
        self.assertNotIn("#f1:checked", styles)
        self.assertIn("grid-column: 2 / -1", styles)


if __name__ == "__main__":
    unittest.main()