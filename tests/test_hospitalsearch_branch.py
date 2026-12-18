import unittest
from pathlib import Path
from unittest.mock import patch

from app.models.hospitalsearch_model import HospitalSearchModel
import seed


ROOT = Path(__file__).resolve().parents[1]


class HospitalSearchDataTests(unittest.TestCase):
    def setUp(self):
        self.facilities = {item["name"]: item for item in seed.FACILITIES}

    def test_conflicting_facility_entries_match_verified_listings(self):
        expected = {
            "Bir Hospital": ("Mahaboudha, Kathmandu 44600", "+977-01-5321119"),
            "Grande International Hospital": ("Dhapasi, Kathmandu 44600", "+977-01-5159266"),
            "Patan Academy of Health Sciences": ("Lagankhel, Lalitpur 44700", "+977-01-5422278"),
            "Kathmandu Medical College Teaching Hospital": (
                "Sinamangal, Kathmandu 44600",
                "+977-01-4576152",
            ),
            "HAMS Hospital": (
                "Mandikhatar Road, Dhumbarahi, Kathmandu 44600",
                "+977-01-4377404",
            ),
            "Nepal Police Hospital": ("Maharajgunj, Kathmandu 44600", "+977-01-5971940"),
            "Bhaktapur Hospital": ("Dudhpati, Bhaktapur 44800", "+977-01-6610798"),
            "Shree Birendra Hospital": ("Chhauni, Kathmandu 44600", "+977-01-5371940"),
        }

        for name, (address, phone) in expected.items():
            with self.subTest(name=name):
                facility = self.facilities[name]
                self.assertEqual(facility["address"], address)
                self.assertEqual(facility["phone"], phone)

    def test_shree_birendra_is_open_24_hours(self):
        facility = self.facilities["Shree Birendra Hospital"]

        self.assertEqual(facility["hours_badge"], "Open 24 hours")
        self.assertEqual(facility["er_hours"], "Open 24 hours")

    def test_missing_verified_hospitals_are_seeded(self):
        names = (
            "Kathmandu Model Hospital",
            "Om Hospital & Research Centre",
            "Vayodha Hospital",
            "Sukraraj Tropical & Infectious Disease Hospital",
            "Paropakar Maternity & Women's Hospital",
            "Nepal Cancer Hospital & Research Centre",
            "Bhaktapur Cancer Hospital",
            "Siddhi Memorial Hospital",
            "Kanti Children's Hospital",
            "Shahid Gangalal National Heart Centre",
        )

        for name in names:
            with self.subTest(name=name):
                self.assertIn(name, self.facilities)


class HospitalSearchModelTests(unittest.TestCase):
    def test_search_includes_pharmacies_and_canonical_trauma_rows(self):
        hospital_rows = [
            {
                "id": 1,
                "name": "Bir Hospital",
                "facility_type": "hospital",
                "city": "Kathmandu",
                "address": "Mahaboudha, Kathmandu 44600",
                "phone": "+977-01-5321119",
                "specialty": "Government tertiary hospital",
                "services": ["Emergency"],
                "hours_badge": "Open 24 hours",
                "er_hours": "Open 24 hours",
                "tags": "Government · Emergency · Trauma",
                "latitude": 27.7056125,
                "longitude": 85.3137698,
            },
            {
                "id": 2,
                "name": "Janta Pharmacy",
                "facility_type": "pharmacy",
                "city": "Kathmandu",
                "address": "Hattisar, Kathmandu 44600",
                "phone": "+977-01-4511568",
                "specialty": "Community pharmacy",
                "services": ["Prescription medicines"],
                "hours_badge": "Open daily, 8:00 AM - 9:00 PM",
                "er_hours": None,
                "tags": "Pharmacy",
                "latitude": 27.7151,
                "longitude": 85.3118,
            },
        ]
        trauma_rows = [
            {
                "id": 3,
                "name": "National Trauma Center",
                "address": "Mahankal, Kathmandu 44600",
                "phone": "+977-01-5326863",
                "trauma_level": "Level I",
                "emergency_24_7": 1,
                "latitude": 27.7042973,
                "longitude": 85.3133088,
            }
        ]

        class FakeDatabase:
            def fetch_all(self, sql, params):
                if "FROM trauma_centers" in sql:
                    return trauma_rows
                return hospital_rows

            def close(self):
                pass

        with patch(
            "app.models.hospitalsearch_model.Database", return_value=FakeDatabase()
        ):
            results = HospitalSearchModel.search()

        categories = {item["name"]: item["category"] for item in results}
        self.assertEqual(categories["Janta Pharmacy"], "pharmacy")
        self.assertEqual(categories["National Trauma Center"], "trauma")
        self.assertEqual(categories["Bir Hospital"], "trauma")
        trauma = next(item for item in results if item["name"] == "National Trauma Center")
        self.assertEqual(trauma["id"], "trauma-3")
        self.assertTrue(trauma["open_24_7"])
        pharmacy = next(item for item in results if item["name"] == "Janta Pharmacy")
        self.assertFalse(pharmacy["open_24_7"])

    def test_duplicate_facility_name_prefers_canonical_trauma_row(self):
        hospital_rows = [
            {
                "id": 1,
                "name": "Bir Hospital",
                "facility_type": "hospital",
                "city": "Kathmandu",
                "address": "Mahaboudha, Kathmandu 44600",
                "phone": "+977-01-5321119",
                "specialty": "Government tertiary hospital",
                "services": [],
                "hours_badge": "Open 24 hours",
                "er_hours": "Open 24 hours",
                "tags": "Trauma",
                "latitude": 27.7056125,
                "longitude": 85.3137698,
            }
        ]
        trauma_rows = [
            {
                "id": 9,
                "name": "Bir Hospital",
                "address": "Mahaboudha, Kathmandu 44600",
                "phone": "+977-01-5321119",
                "trauma_level": "Level I",
                "emergency_24_7": 1,
                "latitude": 27.7056125,
                "longitude": 85.3137698,
            }
        ]

        class FakeDatabase:
            def fetch_all(self, sql, params):
                if "FROM trauma_centers" in sql:
                    return trauma_rows
                return hospital_rows

            def close(self):
                pass

        with patch(
            "app.models.hospitalsearch_model.Database", return_value=FakeDatabase()
        ):
            results = HospitalSearchModel.search()

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["id"], "trauma-9")


class HospitalSearchFrontendTests(unittest.TestCase):
    def test_script_keeps_pharmacy_and_trauma_cards(self):
        script = (ROOT / "app" / "static" / "js" / "hospitalsearch.js").read_text(
            encoding="utf-8"
        )

        self.assertIn("const HOSPITALS = loadHospitals();", script)
        self.assertNotIn('h.category !== "pharmacy"', script)
        self.assertIn("toBoolean", script)
        self.assertIn("profileIdFor", script)


if __name__ == "__main__":
    unittest.main()
