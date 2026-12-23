import unittest
from unittest.mock import patch

from tests.map_emergency_helpers import create_map_emergency_app


class EmergencyFinderFlowTests(unittest.TestCase):
    def setUp(self):
        self.app = create_map_emergency_app()
        self.client = self.app.test_client()

    @patch("app.controllers.emergency_controller.FacilityModel.get_all")
    def test_finder_applies_radius_sort_and_user_location(self, get_all):
        get_all.return_value = [
            {
                "hospital_id": 11,
                "num": 1,
                "radio_id": "facility-11",
                "detail_id": "detail-11",
                "name": "Alka Hospital",
                "facility_type": "Hospital",
                "address": "Jawalakhel, Lalitpur",
                "city": "Lalitpur",
                "tags": "Emergency, Surgery",
                "entrance": "Main gate",
                "hours_badge": "Open 24 hours",
                "services": ["Emergency care"],
                "distance_km": 2.1,
                "drive_mins": 6,
                "emergency_24_7": True,
            }
        ]
        response = self.client.get(
            "/emergencyfinder?lat=27.7172&lng=85.3240&radius=5&sort=name"
        )
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("Distances from your location", html)
        self.assertIn("Sorted by name (A\u2013Z)", html)
        get_all.assert_called_once_with(
            radius_km=5,
            sort="name",
            latitude=27.7172,
            longitude=85.324,
        )

    @patch("app.controllers.emergency_controller.FacilityModel.get_all")
    def test_finder_falls_back_to_kathmandu_for_invalid_coordinates(self, get_all):
        get_all.return_value = []
        response = self.client.get("/emergencyfinder?lat=999&lng=abc")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Location: Kathmandu area", response.get_data(as_text=True))
        self.assertEqual(get_all.call_args.kwargs["latitude"], 27.7172)
        self.assertEqual(get_all.call_args.kwargs["longitude"], 85.324)


if __name__ == "__main__":
    unittest.main()
