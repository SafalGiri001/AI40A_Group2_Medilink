import re
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import Mock, patch

from app.models.doctor_model import DoctorModel
from tests.doctor_helpers import ROOT, FakeDatabase, create_doctor_app, sample_profile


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


class DoctorProfileModelTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
