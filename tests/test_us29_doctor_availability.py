import re
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

from flask import Blueprint, Flask

from app.extensions import csrf, limiter
from app.models.doctor_model import DoctorModel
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
                ("/contact", "contact", "contact"),
                ("/privacy-policy", "privacy", "privacy"),
                ("/terms-of-use", "terms", "terms"),
                ("/first-aid", "first_aid", "first_aid"),
            ],
        )
    )
    app.register_blueprint(_stub_blueprint("calendar", [("/calendar", "index", "calendar")]))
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
            "medicine_reminder",
            [("/medicine-reminder", "index", "medicine-reminder")],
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

    def test_doctor_search_page_uses_shared_portal_layout(self):
        self._log_in()
        self.controller.doctor_model.search.return_value = []
        self.controller.doctor_model.specialties.return_value = []

        response = self.client.get("/doctors")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('class="portal-shell"', html)
        self.assertIn('id="portalMenu"', html)
        self.assertIn('id="q"', html)
        self.assertIn("js/doctor-search.js", html)
        self.assertIn(
            'href="/doctors" class="menu-link active" aria-current="page"', html
        )

    def test_doctor_profile_page_uses_shared_portal_layout(self):
        self._log_in()

        response = self.client.get("/doctors/1")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('class="portal-shell"', html)
        self.assertIn('id="portalMenu"', html)
        self.assertIn(
            'href="/doctors" class="menu-link active" aria-current="page"', html
        )
        self.assertIn('class="profile-toolbar"', html)
        self.assertIn('id="doctorSearchInput"', html)
        self.assertIn('id="openAppointmentsBtn"', html)
        self.assertIn('id="appointmentsModal"', html)
        self.assertIn("js/doctor-profile.js", html)
        self.assertNotIn('class="topbar"', html)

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

        self.assertIn("time-slot-btn available active", html)
        self.assertIn("time-slot-btn booked", html)
        self.assertIn("time-slot-btn unavailable", html)
        self.assertEqual(html.count("data-status="), 3)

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


if __name__ == "__main__":
    unittest.main()
