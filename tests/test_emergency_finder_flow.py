import unittest
from unittest.mock import patch

from tests.map_emergency_helpers import create_map_emergency_app


def _row(
    record_id,
    name,
    *,
    latitude=27.7172,
    longitude=85.3240,
    category="specialty",
    emergency_available=True,
    phone="+977-01-1234567",
):
    return {
        "id": f"hospital-{record_id}",
        "name": name,
        "category": category,
        "category_label": "Specialty Hospital",
        "specialty": "Emergency care",
        "services_summary": "Emergency",
        "city": "Lalitpur",
        "address": "Lalitpur",
        "phone": phone,
        "hours_text": "Open 24 hours",
        "open_24_7": True,
        "emergency_available": 1 if emergency_available else 0,
        "emergency_available_flag": emergency_available,
        "lat": latitude,
        "lng": longitude,
    }


class EmergencyFinderFlowTests(unittest.TestCase):
    def setUp(self):
        self.app = create_map_emergency_app()
        self.client = self.app.test_client()

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_finder_applies_sort_and_user_location(self, search):
        search.return_value = [
            _row(11, "Alka Hospital"),
            _row(
                12,
                "Far Hospital",
                latitude=27.9,
                longitude=85.5,
            ),
        ]
        response = self.client.get(
            "/emergencyfinder?lat=27.7172&lng=85.3240&sort=name"
        )
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("Distances from your location", html)
        self.assertIn('name="lat" id="finderLat" value="27.7172"', html)
        self.assertIn('name="lng" id="finderLng" value="85.324"', html)
        self.assertIn("Sorted by name (A\u2013Z)", html)
        self.assertIn("Alka Hospital", html)
        self.assertIn("Far Hospital", html)
        self.assertLess(html.index("Alka Hospital"), html.index("Far Hospital"))
        search.assert_called_once_with(q="", city="", open24=False)

        search.reset_mock()
        default_response = self.client.get("/emergencyfinder?lat=27.7&lng=85.3")

        self.assertEqual(default_response.status_code, 200)
        self.assertIn("Alka Hospital", default_response.get_data(as_text=True))
        default_html = default_response.get_data(as_text=True)
        self.assertIn("Distances from your location", default_html)
        self.assertIn('name="lat" id="finderLat" value="27.7"', default_html)
        self.assertIn('name="lng" id="finderLng" value="85.3"', default_html)
        self.assertIn("Sorted by distance", default_html)

    @patch("app.controllers.hospital_controller.HospitalModel.get_by_id")
    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_emergency_finder_view_profile_opens_selected_hospital(
        self, search, get_by_id
    ):
        search.return_value = [
            _row(
                4,
                "Clicked Hospital",
                latitude=27.67,
                longitude=85.32,
            )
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
        self.assertIn('id="facility-hospital-4"', finder_html)
        self.assertIn('id="detail-hospital-4"', finder_html)

        profile_response = self.client.get("/hospitalprofile/4")

        self.assertEqual(profile_response.status_code, 200)
        get_by_id.assert_called_once_with(4)
        profile_html = profile_response.get_data(as_text=True)
        self.assertIn("Clicked Hospital", profile_html)
        self.assertIn("Selected hospital overview.", profile_html)

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_finder_falls_back_to_kathmandu_for_invalid_coordinates(self, search):
        search.return_value = [
            _row(1, "Nearby Hospital"),
            _row(2, "Far Hospital", latitude=27.9, longitude=85.5),
        ]

        response = self.client.get(
            "/emergencyfinder?lat=999&lng=abc"
        )

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("Location: Kathmandu area", html)
        self.assertIn("Nearby Hospital", html)
        self.assertIn("Far Hospital", html)
        self.assertIn('name="lat" id="finderLat" value=""', html)
        self.assertIn('name="lng" id="finderLng" value=""', html)


if __name__ == "__main__":
    unittest.main()
