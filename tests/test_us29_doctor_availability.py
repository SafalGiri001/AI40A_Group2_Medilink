import re
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

import pymysql
from flask import Blueprint, Flask

from app.extensions import csrf, limiter
from app.models.doctor_model import DoctorModel, REVIEW_ALREADY_EXISTS_ERROR
from app.routes.doctor_routes import DoctorRoutes


ROOT = Path(__file__).resolve().parents[1]


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)

    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)

    return bp


def create_doctor_app(csrf_enabled=False):
    app = Flask(
        "medilink-us29-tests",
        template_folder=str(ROOT / "app" / "templates"),
        static_folder=str(ROOT / "app" / "static"),
    )
    app.secret_key = "test-secret"
    app.config["WTF_CSRF_ENABLED"] = csrf_enabled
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
    app.register_blueprint(_stub_blueprint("map", [("/map", "facility_map", "map"), ("/hospitalsearch", "hospital_search", "hospitalsearch")]))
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
                ("/emergency-qr", "emergency_qr", "emergency-qr"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint("vault", [("/vault", "vault", "vault")])
    )
    app.register_blueprint(
        _stub_blueprint(
            "dashboard",
            [("/dashboard", "dashboard", "dashboard")],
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

    doctor_routes = DoctorRoutes()
    doctor_routes.register()
    app.register_blueprint(doctor_routes.bp)
    return app, doctor_routes.controller


def sample_profile():
    return {
        "doctor": {
            "id": 1,
            "full_name": "Dr. Demo Doctor",
            "short_name": "Dr. Demo Doctor",
            "specialty": "General Medicine",
            "hospital_name": "Demo Hospital",
            "rating": 4.8,
            "review_count": 0,
            "experience_label": "10 years experience",
            "nmc_reg_no": "NMC-01",
            "license_no": "LIC-01",
            "languages": "English, Nepali",
            "bio": "Demo bio.",
            "image_url": "/static/images/doctors/default-doctor.svg",
            "opd_fee_usd": 20,
            "opd_fee_npr": 600,
            "followup_fee_usd": 12,
            "followup_fee_npr": 360,
            "followup_days": 10,
            "clinic_department": "Outpatient Department",
            "clinic_phone_primary": "01-0000000",
            "clinic_phone_local": "100",
            "clinic_hours": "Sun-Fri, 9:00 AM - 4:00 PM",
        },
        "specialties": ["General Medicine"],
        "education": [
            {"icon_name": "graduation-cap", "credential_text": "MBBS"}
        ],
        "insurances": [],
        "reviews": [],
        "dates": [
            {
                "slot_date": "2099-01-01",
                "slot_month": "January",
                "slot_day": "1",
                "slot_month_short": "Jan",
                "slots": [
                    {
                        "id": 11,
                        "slot_time": "09:00 AM",
                        "status": "available",
                        "consultation_type": "In-person OPD",
                    },
                    {
                        "id": 12,
                        "slot_time": "10:30 AM",
                        "status": "booked",
                        "consultation_type": "Online / Virtual Consultation",
                    },
                    {
                        "id": 13,
                        "slot_time": "01:30 PM",
                        "status": "unavailable",
                        "consultation_type": "In-person OPD",
                    },
                ],
            }
        ],
    }


class DoctorPageTests(unittest.TestCase):
    def setUp(self):
        self.app, self.controller = create_doctor_app()
        self.client = self.app.test_client()
        self.controller.doctor_model = Mock()
        self.controller.doctor_model.get_profile.return_value = sample_profile()
        self.controller.doctor_model.list_summaries.return_value = []
        self.controller.doctor_model.get_patient.return_value = {
            "id": 5,
            "full_name": "Asha Rai",
            "patient_code": "P-001",
        }

    def _log_in(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

    def test_doctor_page_shows_demo_labels_and_slot_states(self):
        self._log_in()

        response = self.client.get("/doctors/1")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)

        for text in (
            "Book a demo appointment (Demo)",
            "Reserve Demo Slot",
            "My Demo Appointments",
            "No hospital or doctor is notified",
            "slot-legend",
            "In-person OPD",
            "Online / Virtual Consultation",
        ):
            with self.subTest(text=text):
                self.assertIn(text, html)

        for old in (
            "Book an appointment",
            "Book Appointment",
            "My Booked Appointments",
        ):
            with self.subTest(old=old):
                self.assertNotIn(old, html)

        self.assertIn('placeholder="Search doctors or clinics"', html)
        self.assertIn("time-slot-btn available active", html)
        self.assertIn("time-slot-btn booked", html)
        self.assertIn("time-slot-btn unavailable", html)
        self.assertEqual(html.count("data-status="), 3)

    def test_doctor_profile_uses_singular_review_label_for_one_review(self):
        profile = sample_profile()
        profile["doctor"]["review_count"] = 1
        profile["doctor"]["rating"] = 4.0
        profile["reviews"] = [
            {"patient_name": "Alex", "rating": 4, "comment": "nice"}
        ]
        self.controller.doctor_model.get_profile.return_value = profile
        self._log_in()

        response = self.client.get("/doctors/1")
        html = response.get_data(as_text=True)

        self.assertIn(
            '<span id="doctorReviewCount">1</span> '
            '<span id="doctorReviewCountWord">review</span>',
            html,
        )
        self.assertIn(
            '<span id="reviewsCountLink">1</span> '
            '<span id="reviewsCountWord">review</span>',
            html,
        )

    def test_doctor_api_returns_availability_shape(self):
        self._log_in()

        response = self.client.get("/api/doctors/1")
        self.assertEqual(response.status_code, 200)
        slots = response.get_json()["dates"][0]["slots"]
        self.assertEqual(
            set(slots[0].keys()),
            {"id", "slot_time", "status", "consultation_type"},
        )
        self.assertEqual(
            {slot["status"] for slot in slots},
            {"available", "booked", "unavailable"},
        )

    def test_appointments_endpoints_require_login(self):
        self.assertEqual(self.client.get("/api/appointments").status_code, 401)
        self.assertEqual(
            self.client.post("/api/appointments", json={}).status_code, 401
        )


class AppointmentControllerTests(unittest.TestCase):
    def setUp(self):
        self.app, self.controller = create_doctor_app()
        self.client = self.app.test_client()
        self.controller.doctor_model = Mock()
        self.controller.doctor_model.get_patient.return_value = {
            "id": 5,
            "full_name": "Asha Rai",
            "patient_code": "P-001",
        }
        self._log_in()

    def _log_in(self):
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

    def test_valid_demo_reservation_returns_201(self):
        self.controller.doctor_model.book_appointment.return_value = (
            {
                "id": 21,
                "doctor_name": "Dr. Demo Doctor",
                "date": "2099-01-01",
                "time": "09:00 AM",
                "consultation_type": "In-person OPD",
                "fee_label": "$20 / Rs. 600",
                "status": "Demo Reserved",
            },
            None,
        )

        response = self.client.post(
            "/api/appointments",
            json={"doctor_id": 1, "slot_id": 11, "consultation_type": "In-person OPD"},
        )

        self.assertEqual(response.status_code, 201)
        body = response.get_json()
        self.assertEqual(body["appointment"]["status"], "Demo Reserved")
        self.controller.doctor_model.book_appointment.assert_called_once_with(
            5, 1, 11, "In-person OPD"
        )

    def test_booking_error_returns_409(self):
        self.controller.doctor_model.book_appointment.return_value = (
            None,
            "This time slot has already been booked.",
        )

        response = self.client.post(
            "/api/appointments", json={"doctor_id": 1, "slot_id": 11}
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.get_json()["error"], "This time slot has already been booked."
        )

    def test_consultation_type_defaults_and_is_truncated(self):
        self.controller.doctor_model.book_appointment.return_value = (
            {"id": 1, "status": "Demo Reserved"},
            None,
        )

        self.client.post("/api/appointments", json={"doctor_id": 1, "slot_id": 11})
        self.controller.doctor_model.book_appointment.assert_called_with(
            5, 1, 11, "In-person OPD"
        )

        self.client.post(
            "/api/appointments",
            json={"doctor_id": 1, "slot_id": 11, "consultation_type": "x" * 90},
        )
        self.controller.doctor_model.book_appointment.assert_called_with(
            5, 1, 11, "x" * 60
        )

    def test_malformed_payloads_return_400_json_not_500(self):
        cases = [
            [1, 2],
            {"doctor_id": True, "slot_id": 11},
            {"doctor_id": 1, "slot_id": False},
            {"doctor_id": 1e308 * 10, "slot_id": 11},
            {"doctor_id": "abc", "slot_id": 11},
            {"doctor_id": 1, "slot_id": 11.5},
            {"doctor_id": None, "slot_id": 11},
            {},
        ]
        for payload in cases:
            with self.subTest(payload=payload):
                response = self.client.post("/api/appointments", json=payload)
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.get_json())

        self.controller.doctor_model.book_appointment.assert_not_called()

    def test_invalid_json_body_returns_400(self):
        response = self.client.post(
            "/api/appointments",
            data="not json",
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)


class AppointmentCsrfTests(unittest.TestCase):
    def setUp(self):
        self.app, self.controller = create_doctor_app(csrf_enabled=True)
        self.client = self.app.test_client()
        self.controller.doctor_model = Mock()
        self.controller.doctor_model.get_profile.return_value = sample_profile()
        self.controller.doctor_model.list_summaries.return_value = []
        self.controller.doctor_model.get_patient.return_value = {
            "id": 5,
            "full_name": "Asha Rai",
            "patient_code": "P-001",
        }
        self.controller.doctor_model.book_appointment.return_value = (
            {"id": 1, "status": "Demo Reserved"},
            None,
        )
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

    def _csrf_token(self):
        html = self.client.get("/doctors/1").get_data(as_text=True)
        match = re.search(r'window\.CSRF_TOKEN = "([^"]+)"', html)
        return match.group(1)

    def test_missing_csrf_token_returns_400(self):
        response = self.client.post(
            "/api/appointments", json={"doctor_id": 1, "slot_id": 11}
        )
        self.assertEqual(response.status_code, 400)
        self.controller.doctor_model.book_appointment.assert_not_called()

    def test_valid_csrf_token_allows_booking(self):
        response = self.client.post(
            "/api/appointments",
            json={"doctor_id": 1, "slot_id": 11},
            headers={"X-CSRFToken": self._csrf_token()},
        )
        self.assertEqual(response.status_code, 201)


class ReviewControllerTests(unittest.TestCase):
    def setUp(self):
        self.app, self.controller = create_doctor_app()
        self.client = self.app.test_client()
        self.controller.doctor_model = Mock()
        self.controller.doctor_model.get_patient.return_value = {
            "id": 5,
            "full_name": "Asha Rai",
            "patient_code": "P-001",
        }
        with self.client.session_transaction() as session:
            session["user_id"] = 1
            session["user_name"] = "Asha Rai"

    def test_valid_review_passes_user_id_to_model(self):
        self.controller.doctor_model.add_review.return_value = (
            {
                "patient_name": "Asha Rai",
                "rating": 5,
                "comment": "Very helpful",
                "rating_average": 5.0,
                "review_count": 1,
            },
            None,
        )

        response = self.client.post(
            "/api/doctors/1/reviews",
            json={"rating": 5, "comment": " Very helpful "},
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.get_json()["review"]["review_count"], 1)
        self.controller.doctor_model.add_review.assert_called_once_with(
            1, "Asha Rai", 5, "Very helpful", user_id=1
        )

    def test_malformed_review_payloads_return_400(self):
        cases = [
            [1, 2],
            {"rating": True, "comment": "Very helpful"},
            {"rating": 4.5, "comment": "Very helpful"},
            {"rating": "5", "comment": "Very helpful"},
            {"rating": 5, "comment": ["Very helpful"]},
            {"rating": 5, "comment": 123},
            {"rating": 5, "comment": "ok"},
            {},
        ]
        for payload in cases:
            with self.subTest(payload=payload):
                response = self.client.post("/api/doctors/1/reviews", json=payload)
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.get_json())

        self.controller.doctor_model.add_review.assert_not_called()

    def test_duplicate_review_returns_409(self):
        self.controller.doctor_model.add_review.return_value = (
            None,
            REVIEW_ALREADY_EXISTS_ERROR,
        )

        response = self.client.post(
            "/api/doctors/1/reviews",
            json={"rating": 5, "comment": "Very helpful"},
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.get_json()["error"], REVIEW_ALREADY_EXISTS_ERROR)

    def test_unknown_doctor_review_returns_404(self):
        self.controller.doctor_model.add_review.return_value = (
            None,
            "Doctor not found.",
        )

        response = self.client.post(
            "/api/doctors/999/reviews",
            json={"rating": 5, "comment": "Very helpful"},
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json()["error"], "Doctor not found.")


class FakeDatabase:
    def __init__(self, one_rows=None, all_rows=None, affected=1, lastrowid=77):
        self.one_rows = list(one_rows or [])
        self.all_rows = list(all_rows or [])
        self.affected = affected
        self.lastrowid = lastrowid
        self.calls = []
        self.in_transaction = False
        self.commits = 0
        self.rollbacks = 0
        self.auto_commits = 0

    def fetch_one(self, query, params=None):
        self.calls.append(("fetch_one", query, params))
        if "ROW_COUNT" in query:
            return {"affected": self.affected}
        return self.one_rows.pop(0) if self.one_rows else None

    def fetch_all(self, query, params=None):
        self.calls.append(("fetch_all", query, params))
        return self.all_rows.pop(0) if self.all_rows else []

    def execute(self, query, params=None):
        self.calls.append(("execute", query, params))
        if not self.in_transaction:
            self.auto_commits += 1
        return self.lastrowid

    def transaction(self):
        db = self

        class _Transaction:
            def __enter__(self):
                db.in_transaction = True
                db.calls.append(("transaction_enter", "", None))
                return db

            def __exit__(self, exc_type, exc, tb):
                db.in_transaction = False
                if exc_type is None:
                    db.commits += 1
                else:
                    db.rollbacks += 1
                return False

        return _Transaction()

    def close(self):
        pass


class DoctorModelAvailabilityTests(unittest.TestCase):
    def _future_slot(self, **overrides):
        slot = {
            "id": 11,
            "slot_date": (date.today() + timedelta(days=1)).isoformat(),
            "slot_time": "09:00 AM",
            "slot_status": "available",
            "consultation_type": "Online / Virtual Consultation",
            "doctor_name": "Dr. Demo Doctor",
            "opd_fee_usd": 20,
            "opd_fee_npr": 600,
            "doctor_available": 1,
        }
        slot.update(overrides)
        return slot

    @patch("app.models.doctor_model.Database")
    def test_get_profile_reads_status_and_consultation_type(self, database_class):
        doctor = {
            "id": 1,
            "rating": 4.8,
            "review_count": 0,
        }
        today = date.today().isoformat()
        slots = [
            {
                "id": 1,
                "slot_date": today,
                "slot_month": "Dec",
                "slot_day": "1",
                "slot_month_short": "Dec",
                "slot_time": "09:00 AM",
                "slot_status": "booked",
                "consultation_type": "In-person OPD",
            },
            {
                "id": 2,
                "slot_date": today,
                "slot_month": "Dec",
                "slot_day": "1",
                "slot_month_short": "Dec",
                "slot_time": "10:30 AM",
                "slot_status": None,
                "consultation_type": None,
            },
            {
                "id": 3,
                "slot_date": today,
                "slot_month": "Dec",
                "slot_day": "1",
                "slot_month_short": "Dec",
                "slot_time": "01:30 PM",
                "slot_status": "unavailable",
                "consultation_type": "Online / Virtual Consultation",
            },
            {
                "id": 4,
                "slot_date": today,
                "slot_month": "Dec",
                "slot_day": "1",
                "slot_month_short": "Dec",
                "slot_time": "03:30 PM",
                "slot_status": "weird",
                "consultation_type": "Online / Virtual Consultation",
            },
        ]
        db = FakeDatabase(
            one_rows=[doctor],
            all_rows=[[], [], [], [], slots],
        )
        database_class.return_value = db
        model = DoctorModel()

        profile = model.get_profile(1)

        slots_query = [
            query for kind, query, _ in db.calls if kind == "fetch_all"
        ][-1]
        self.assertIn("slot_status", slots_query)
        self.assertIn("consultation_type", slots_query)
        self.assertNotIn("is_booked", slots_query)

        result = profile["dates"][0]["slots"]
        self.assertEqual(
            [(s["status"], s["consultation_type"]) for s in result],
            [
                ("booked", "In-person OPD"),
                ("available", "In-person OPD"),
                ("unavailable", "Online / Virtual Consultation"),
                ("available", "Online / Virtual Consultation"),
            ],
        )
        self.assertNotIn("is_booked", result[0])

    @patch("app.models.doctor_model.Database")
    def test_get_profile_reconciles_reviews_with_rating_summary(self, database_class):
        doctor = {
            "id": 1,
            "rating": 4.8,
            "review_count": 0,
        }
        reviews = [
            {"patient_name": "Alex", "rating": 4, "comment": "nice"},
            {"patient_name": "Sita", "rating": 5, "comment": "great"},
        ]
        db = FakeDatabase(
            one_rows=[doctor],
            all_rows=[[], [], [], reviews, []],
        )
        database_class.return_value = db
        model = DoctorModel()

        profile = model.get_profile(1)

        self.assertEqual(profile["doctor"]["review_count"], 2)
        self.assertEqual(profile["doctor"]["rating"], 4.5)


    @patch("app.models.doctor_model.Database")
    def test_get_profile_sorts_malformed_slot_times_last(self, database_class):
        doctor = {"id": 1, "rating": 4.8, "review_count": 0}
        today = date.today().isoformat()
        slots = [
            {
                "id": 1,
                "slot_date": today,
                "slot_month": "Dec",
                "slot_day": "1",
                "slot_month_short": "Dec",
                "slot_time": "not a time",
                "slot_status": "available",
                "consultation_type": "In-person OPD",
            },
            {
                "id": 2,
                "slot_date": today,
                "slot_month": "Dec",
                "slot_day": "1",
                "slot_month_short": "Dec",
                "slot_time": "09:00 AM",
                "slot_status": "available",
                "consultation_type": "In-person OPD",
            },
        ]
        db = FakeDatabase(
            one_rows=[doctor],
            all_rows=[[], [], [], [], slots],
        )
        database_class.return_value = db

        profile = DoctorModel().get_profile(1)

        times = [slot["slot_time"] for slot in profile["dates"][0]["slots"]]
        self.assertEqual(times, ["09:00 AM", "not a time"])

    @patch("app.models.doctor_model.Database")
    def test_book_appointment_reserves_slot_atomically(self, database_class):
        db = FakeDatabase(one_rows=[self._future_slot()], affected=1, lastrowid=99)
        database_class.return_value = db
        model = DoctorModel()

        appointment, error = model.book_appointment(
            5, 1, 11, "In-person OPD"
        )

        self.assertIsNone(error)
        self.assertEqual(appointment["status"], "Demo Reserved")
        self.assertEqual(appointment["id"], 99)
        self.assertEqual(
            appointment["consultation_type"], "Online / Virtual Consultation"
        )
        self.assertEqual(db.commits, 1)
        self.assertEqual(db.auto_commits, 0)

        updates = [
            (query, params)
            for kind, query, params in db.calls
            if kind == "execute" and query.strip().startswith("UPDATE")
        ]
        self.assertEqual(len(updates), 1)
        self.assertIn("WHERE id = %s AND doctor_id = %s AND slot_status = 'available'", updates[0][0])
        self.assertEqual(updates[0][1], (11, 1))

        inserts = [
            (query, params)
            for kind, query, params in db.calls
            if kind == "execute" and query.strip().startswith("INSERT")
        ]
        self.assertEqual(len(inserts), 1)
        self.assertIn("'Demo Reserved'", inserts[0][0])
        self.assertEqual(
            inserts[0][1],
            (
                5,
                1,
                11,
                self._future_slot()["slot_date"],
                "09:00 AM",
                "Online / Virtual Consultation",
                "$20 / Rs. 600",
            ),
        )

    @patch("app.models.doctor_model.Database")
    def test_book_appointment_rejections(self, database_class):
        cases = [
            (None, "not available"),
            (self._future_slot(slot_status="booked"), "already been booked"),
            (self._future_slot(slot_status="unavailable"), "unavailable"),
            (
                self._future_slot(
                    slot_date=(date.today() - timedelta(days=1)).isoformat()
                ),
                "past",
            ),
            (self._future_slot(doctor_available=0), "not currently accepting"),
        ]
        for slot, expected_error in cases:
            with self.subTest(expected_error=expected_error):
                db = FakeDatabase(one_rows=[slot])
                database_class.return_value = db
                model = DoctorModel()

                appointment, error = model.book_appointment(5, 1, 11, "In-person OPD")

                self.assertIsNone(appointment)
                self.assertIn(expected_error, error)
                writes = [
                    query
                    for kind, query, _ in db.calls
                    if kind == "execute"
                ]
                self.assertEqual(writes, [])

    @patch("app.models.doctor_model.Database")
    def test_book_appointment_loses_race_returns_error(self, database_class):
        db = FakeDatabase(one_rows=[self._future_slot()], affected=0)
        database_class.return_value = db
        model = DoctorModel()

        appointment, error = model.book_appointment(5, 1, 11, "In-person OPD")

        self.assertIsNone(appointment)
        self.assertEqual(error, "This time slot is no longer available.")
        inserts = [
            query
            for kind, query, _ in db.calls
            if kind == "execute" and query.strip().startswith("INSERT")
        ]
        self.assertEqual(inserts, [])

    @patch("app.models.doctor_model.Database")
    def test_get_profile_never_uses_is_booked(self, database_class):
        db = FakeDatabase(
            one_rows=[{"id": 1, "rating": 4.8, "review_count": 0}],
            all_rows=[[], [], [], [], []],
        )
        database_class.return_value = db
        model = DoctorModel()

        model.get_profile(1)

        for kind, query, _ in db.calls:
            self.assertNotIn("is_booked", query)

    @patch("app.models.doctor_model.Database")
    def test_add_review_inserts_and_updates_summary_in_transaction(
        self, database_class
    ):
        db = FakeDatabase(
            one_rows=[
                {"id": 1},
                None,
                {"total": 1, "average": 5.0},
            ]
        )
        database_class.return_value = db
        model = DoctorModel()

        review, error = model.add_review(
            1, "Asha Rai", 5, "Very helpful", user_id=7
        )

        self.assertIsNone(error)
        self.assertEqual(review["rating_average"], 5.0)
        self.assertEqual(review["review_count"], 1)
        self.assertEqual(db.commits, 1)
        self.assertEqual(db.auto_commits, 0)
        inserts = [
            (query, params)
            for kind, query, params in db.calls
            if kind == "execute" and query.strip().startswith("INSERT")
        ]
        updates = [
            (query, params)
            for kind, query, params in db.calls
            if kind == "execute" and query.strip().startswith("UPDATE")
        ]
        self.assertEqual(len(inserts), 1)
        self.assertIn("user_id", inserts[0][0])
        self.assertEqual(inserts[0][1], (1, 7, "Asha Rai", 5, "Very helpful"))
        self.assertEqual(len(updates), 1)
        self.assertEqual(updates[0][1], (1, 5.0, 1))

    @patch("app.models.doctor_model.Database")
    def test_add_review_rejects_second_review_by_same_user(self, database_class):
        db = FakeDatabase(one_rows=[{"id": 1}, {"id": 55}])
        database_class.return_value = db
        model = DoctorModel()

        review, error = model.add_review(
            1, "Asha Rai", 5, "Second review", user_id=7
        )

        self.assertIsNone(review)
        self.assertEqual(error, REVIEW_ALREADY_EXISTS_ERROR)
        writes = [
            query for kind, query, _ in db.calls if kind == "execute"
        ]
        self.assertEqual(writes, [])

    @patch("app.models.doctor_model.Database")
    def test_add_review_handles_unique_key_race(self, database_class):
        class RaceDatabase(FakeDatabase):
            def execute(self, query, params=None):
                self.calls.append(("execute", query, params))
                raise self.integrity_error

        db = RaceDatabase(
            one_rows=[{"id": 1}, None],
        )
        db.integrity_error = pymysql.err.IntegrityError(1062, "Duplicate entry")
        database_class.return_value = db
        model = DoctorModel()

        review, error = model.add_review(
            1, "Asha Rai", 5, "Very helpful", user_id=7
        )

        self.assertIsNone(review)
        self.assertEqual(error, REVIEW_ALREADY_EXISTS_ERROR)


class SeedReviewConsistencyTests(unittest.TestCase):
    def test_seeded_doctors_have_coherent_review_summaries(self):
        import seed

        for doctor in seed.DOCTORS:
            with self.subTest(doctor=doctor["full_name"]):
                reviews = doctor["reviews"]
                self.assertTrue(reviews)
                average = round(
                    sum(rating for _, rating, _ in reviews) / len(reviews), 1
                )
                self.assertEqual(doctor["review_count"], len(reviews))
                self.assertEqual(doctor["rating"], average)

    def test_seed_update_does_not_overwrite_review_summary(self):
        source = (ROOT / "seed.py").read_text(encoding="utf-8")
        self.assertIn('if column not in ("rating", "review_count")', source)
        self.assertIn("UPDATE doctors SET review_count = %s, rating = %s", source)


class DoctorSearchSpecialtyTests(unittest.TestCase):
    @patch("app.models.doctor_model.Database")
    def test_search_returns_all_specialties_for_client_filtering(self, database_class):
        row = {
            "id": 1,
            "full_name": "Dr. Maya Shrestha",
            "short_name": "Dr. Maya Shrestha",
            "specialty": "Cardiology",
            "specialties_list": "Cardiology||General Medicine",
            "qualification": "MBBS",
            "rating": "4.8",
            "review_count": 5,
            "experience_years": 10,
            "experience_label": "10 years experience",
            "opd_fee_usd": 30,
            "opd_fee_npr": 900,
            "image_url": "/img.jpg",
            "available": 1,
            "hospital_id": 2,
            "hospital_name": "Demo Hospital",
            "slots_today": 2,
            "next_slot_date": None,
        }
        fallback_row = {**row, "id": 2, "specialties_list": None}
        db = FakeDatabase(all_rows=[[row, fallback_row]])
        database_class.return_value = db
        model = DoctorModel()

        results = model.search()

        self.assertEqual(
            results[0]["specialties"], ["Cardiology", "General Medicine"]
        )
        self.assertEqual(results[1]["specialties"], ["Cardiology"])
        self.assertNotIn("specialties_list", results[0])
        self.assertIn("GROUP_CONCAT", db.calls[0][1])

    def test_search_markup_and_script_use_all_specialties(self):
        template = (
            ROOT / "app" / "templates" / "doctor-search.html"
        ).read_text(encoding="utf-8")
        script = (
            ROOT / "app" / "static" / "js" / "doctor-search.js"
        ).read_text(encoding="utf-8")
        self.assertIn("data-specialties=", template)
        self.assertIn("doctor_specialties|join(' ')", template)
        self.assertIn("card.dataset.specialties", script)
        self.assertIn('split("|")', script)
        self.assertIn("cardSpecialties.includes(specialty.trim().toLowerCase())", script)


class DoctorProfileHistoryTests(unittest.TestCase):
    def test_profile_script_restores_doctor_on_popstate_without_repushing(self):
        script = (
            ROOT / "app" / "static" / "js" / "doctor-profile.js"
        ).read_text(encoding="utf-8")
        for snippet in (
            "async function loadDoctorFromDatabase(doctorId, { pushHistory = true } = {})",
            "if (pushHistory && window.history && window.history.pushState)",
            'window.addEventListener("popstate"',
            r"/^\/doctors\/(\d+)\/?$/",
            "loadDoctorFromDatabase(doctorId, { pushHistory: false })",
        ):
            self.assertIn(snippet, script)


class SeedHospitalDepartmentTests(unittest.TestCase):
    def test_doctor_hospitals_get_department_rows_without_duplicates(self):
        import seed

        departments = seed._doctor_hospital_departments()
        keys = [
            (row["hospital"], row["name"], row["doctor"]) for row in departments
        ]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertTrue(departments)
        for doctor in seed.DOCTORS:
            hospital = doctor["hospital"]
            matching = [
                row
                for row in departments
                if row["hospital"] == hospital and row["doctor"] == doctor["full_name"]
            ]
            self.assertEqual(len(matching), 1)
            row = matching[0]
            self.assertTrue(row["name"].endswith(" Department"))
            self.assertEqual(row["tags"], doctor["qualification"])
            self.assertEqual(row["role"], "Consultant")


class SeedSlotRollingTests(unittest.TestCase):
    def test_missing_slot_entries_fills_each_of_the_next_four_days(self):
        import seed

        today = date(2026, 12, 21)
        missing = seed._missing_slot_entries(today, [])

        self.assertEqual(len(missing), 4 * len(seed.SLOT_TIMES))
        dates = sorted({day.isoformat() for day, _ in missing})
        self.assertEqual(
            dates,
            ["2026-12-22", "2026-12-23", "2026-12-24", "2026-12-25"],
        )

    def test_missing_slot_entries_only_adds_absent_days_or_times(self):
        import seed

        today = date(2026, 12, 21)
        existing = [
            {"slot_date": "2026-12-22", "slot_time": slot_time}
            for slot_time in seed.SLOT_TIMES
        ]
        existing += [
            {
                "slot_date": "2026-12-23",
                "slot_time": time,
            }
            for time in seed.SLOT_TIMES
        ]
        existing.append({"slot_date": "2026-12-24", "slot_time": "09:00 AM"})
        existing.append({"slot_date": "2026-12-21", "slot_time": "09:00 AM"})

        missing = seed._missing_slot_entries(today, existing)

        self.assertEqual(
            {(day.isoformat(), time) for day, time in missing},
            {
                ("2026-12-24", "10:30 AM"),
                ("2026-12-24", "01:30 PM"),
                ("2026-12-24", "03:30 PM"),
                ("2026-12-25", "09:00 AM"),
                ("2026-12-25", "10:30 AM"),
                ("2026-12-25", "01:30 PM"),
                ("2026-12-25", "03:30 PM"),
            },
        )


if __name__ == "__main__":
    unittest.main()
