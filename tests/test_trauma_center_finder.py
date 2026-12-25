import unittest
from unittest.mock import patch

from tests.map_emergency_helpers import ROOT, create_map_emergency_app


def _row(identifier, name, category, label, *, address="Kathmandu"):
    return {
        "id": identifier,
        "name": name,
        "category": category,
        "category_label": label,
        "specialty": "Emergency care",
        "services_summary": "Emergency",
        "city": "Kathmandu",
        "address": address,
        "phone": "+977-01-1234567",
        "hours_text": "Open 24 hours",
        "open_24_7": True,
        "emergency_available": 1,
        "emergency_available_flag": True,
        "lat": 27.7172,
        "lng": 85.3240,
    }


class TraumaCenterFinderFlowTests(unittest.TestCase):
    def setUp(self):
        self.app = create_map_emergency_app()
        self.client = self.app.test_client()

    def test_map_script_requests_trauma_centers_from_user_coordinates(self):
        script = (ROOT / "app" / "static" / "js" / "map.js").read_text(encoding="utf-8")
        for snippet in (
            "/api/trauma-centers?lat=${coords.latitude}&lng=${coords.longitude}",
            "Showing trauma centers near Kathmandu.",
        ):
            self.assertIn(snippet, script)

    def test_trauma_centers_api_requires_coordinates(self):
        response = self.client.get("/api/trauma-centers")
        self.assertEqual(response.status_code, 400)
        self.assertIn("lat and lng", response.get_json()["error"])

    @patch("app.controllers.map_controller.TraumaCenterModel.nearby")
    def test_trauma_centers_api_returns_centers_nearest_first(self, nearby):
        nearby.return_value = [
            {"id": 3, "name": "Nepal Police Hospital", "distance_km": 1.5},
            {"id": 2, "name": "Bir Hospital", "distance_km": 1.6},
            {"id": 1, "name": "National Trauma Center", "distance_km": 1.8},
        ]
        response = self.client.get("/api/trauma-centers?lat=27.7172&lng=85.3240")
        self.assertEqual(response.status_code, 200)
        centers = response.get_json()
        names = [center["name"] for center in centers]
        self.assertEqual(
            names,
            ["Nepal Police Hospital", "Bir Hospital", "National Trauma Center"],
        )
        distances = [center["distance_km"] for center in centers]
        self.assertEqual(distances, sorted(distances))
        nearby.assert_called_once_with(27.7172, 85.324)


class HospitalDirectoryTraumaTests(unittest.TestCase):
    def setUp(self):
        self.app = create_map_emergency_app()
        self.client = self.app.test_client()

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_hospital_search_only_renders_hospital_rows(self, search):
        search.return_value = [
            _row(
                "hospital-7",
                "Om Hospital",
                "specialty",
                "Specialty Hospital",
                address="Chabahil, Kathmandu",
            ),
            _row(
                "trauma-19",
                "Alka Hospital Trauma Unit",
                "trauma",
                "Trauma Center",
                address="Jawalakhel, Lalitpur",
            ),
        ]

        response = self.client.get("/hospitalsearch")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('action="/hospitalsearch"', html)
        self.assertIn('name="type" value="hospital"', html)
        self.assertIn("Om Hospital", html)
        self.assertIn('href="/hospitalprofile/7"', html)
        self.assertIn("View hospital profile", html)
        self.assertNotIn("Alka Hospital Trauma Unit", html)
        self.assertNotIn("/hospitalprofile/trauma/19", html)

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_trauma_finder_only_renders_trauma_centers_and_links_profiles(self, search):
        search.return_value = [
            _row(
                "hospital-7",
                "Om Hospital",
                "specialty",
                "Specialty Hospital",
                address="Chabahil, Kathmandu",
            ),
            _row(
                "trauma-19",
                "Alka Hospital Trauma Unit",
                "trauma",
                "Trauma Center",
                address="Jawalakhel, Lalitpur",
            ),
        ]

        response = self.client.get("/find-care?type=trauma")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('name="type" value="trauma"', html)
        self.assertIn("1 trauma center", html)
        self.assertIn("Alka Hospital Trauma Unit", html)
        self.assertIn('id="facility-trauma-19"', html)
        self.assertIn('id="detail-trauma-19"', html)
        self.assertIn('href="/hospitalprofile/trauma/19"', html)
        self.assertIn("View trauma center profile", html)
        self.assertNotIn("Om Hospital", html)
        self.assertNotIn("/hospitalprofile/7", html)

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_all_mode_links_hospital_and_trauma_profiles(self, search):
        search.return_value = [
            _row(
                "hospital-7",
                "Om Hospital",
                "specialty",
                "Specialty Hospital",
                address="Chabahil, Kathmandu",
            ),
            _row(
                "trauma-19",
                "Alka Hospital Trauma Unit",
                "trauma",
                "Trauma Center",
                address="Jawalakhel, Lalitpur",
            ),
        ]

        response = self.client.get("/find-care")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("2 facilities", html)
        self.assertIn('href="/hospitalprofile/7"', html)
        self.assertIn('href="/hospitalprofile/trauma/19"', html)


if __name__ == "__main__":
    unittest.main()
