import unittest
from unittest.mock import patch

from app.models.doctor_model import DoctorModel
from tests.doctor_helpers import ROOT, FakeDatabase, create_doctor_app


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


class DoctorRouteAccessTests(unittest.TestCase):
    def test_doctor_routes_require_login(self):
        app, _ = create_doctor_app()
        client = app.test_client()
        for path in ("/doctors", "/find-hospital", "/doctors/1"):
            with self.subTest(path=path):
                response = client.get(path)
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
                response = client.open(path, method=method)
                self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
