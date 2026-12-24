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
        self.assertIn('value="27.7172"', html)
        self.assertIn('value="85.324"', html)
        self.assertIn("Sorted by name (A\u2013Z)", html)
        get_all.assert_called_once_with(
            radius_km=5,
            sort="name",
            latitude=27.7172,
            longitude=85.324,
        )

        get_all.reset_mock()
        default_response = self.client.get("/emergencyfinder?lat=27.7&lng=85.3")

        self.assertEqual(default_response.status_code, 200)
        get_all.assert_called_once_with(
            radius_km=None,
            sort="distance",
            latitude=27.7,
            longitude=85.3,
        )
        default_html = default_response.get_data(as_text=True)
        self.assertIn("Distances from your location", default_html)
        self.assertIn('value="27.7"', default_html)
        self.assertIn('value="85.3"', default_html)

    @patch("app.controllers.hospital_controller.HospitalModel.get_by_id")
    @patch("app.controllers.emergency_controller.FacilityModel.get_all")
    def test_emergency_finder_view_profile_opens_selected_hospital(
        self, get_all, get_by_id
    ):
        get_all.return_value = [
            {
                "hospital_id": 4,
                "num": 1,
                "radio_id": "facility-4",
                "detail_id": "detail-4",
                "name": "Clicked Hospital",
                "facility_type": "hospital",
                "address": "Lalitpur",
                "tags": "Emergency",
                "entrance": "",
                "hours_badge": "Open 24 hours",
                "services": ["Emergency"],
                "distance_km": 1.2,
                "drive_mins": 4,
                "phone": "+977-01-1234567",
            }
        ]
        get_by_id.return_value = {
            "id": 4,
            "name": "Clicked Hospital",
            "facility_type": "hospital",
            "city": "Kathmandu",
            "overview": "Selected hospital overview.",
            "address": "Lalitpur",
            "latitude": 27.67,
            "longitude": 85.32,
            "phone": "+977-01-1234567",
            "opd_hours": "8-5",
            "er_hours": "Open 24 hours",
            "emergency_phone": "+977-01-9111111",
            "departments": [],
            "facilities": [],
        }

        finder_response = self.client.get("/emergencyfinder")

        self.assertEqual(finder_response.status_code, 200)
        finder_html = finder_response.get_data(as_text=True)
        self.assertIn('href="/hospitalprofile/4"', finder_html)

        profile_response = self.client.get("/hospitalprofile/4")

        self.assertEqual(profile_response.status_code, 200)
        get_by_id.assert_called_once_with(4)
        profile_html = profile_response.get_data(as_text=True)
        self.assertIn("Clicked Hospital", profile_html)
        self.assertIn("Selected hospital overview.", profile_html)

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
