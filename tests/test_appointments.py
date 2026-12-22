import re
import unittest
from datetime import date, timedelta
from unittest.mock import Mock, patch

from app.models.doctor_model import DoctorModel
from tests.doctor_helpers import FakeDatabase, create_doctor_app, sample_profile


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


class AppointmentModelTests(unittest.TestCase):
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

if __name__ == "__main__":
    unittest.main()
