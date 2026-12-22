import unittest
from unittest.mock import Mock, patch

import pymysql

from app.models.doctor_model import DoctorModel, REVIEW_ALREADY_EXISTS_ERROR
from tests.doctor_helpers import FakeDatabase, create_doctor_app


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


class ReviewModelTests(unittest.TestCase):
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

if __name__ == "__main__":
    unittest.main()
