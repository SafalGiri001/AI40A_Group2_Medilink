import unittest
from unittest.mock import patch

from tests.map_emergency_helpers import create_map_emergency_app


def _trauma_row():
    return {
        "id": "trauma-53",
        "hospital_id": None,
        "trauma_id": 53,
        "num": 1,
        "radio_id": "facility-trauma-53",
        "detail_id": "detail-trauma-53",
        "name": "Bir Trauma Unit",
        "facility_type": "Trauma Center",
        "address": "Mahaboudha, Kathmandu",
        "tags": "Trauma Center",
        "entrance": "",
        "hours_badge": "Open 24 hours",
        "services": ["24/7 Emergency Care"],
        "distance_km": 0.8,
        "drive_mins": 2,
        "is_trauma": True,
        "emergency_24_7": True,
    }


def _hospital_row():
    return {
        "id": "hospital-11",
        "hospital_id": 11,
        "trauma_id": None,
        "num": 2,
        "radio_id": "facility-11",
        "detail_id": "detail-11",
        "name": "Norvic Hospital",
        "facility_type": "Hospital",
        "address": "Thapathali, Kathmandu",
        "tags": "Hospital",
        "entrance": "",
        "hours_badge": "Open 24 hours",
        "services": ["Emergency Care"],
        "distance_km": 1.2,
        "drive_mins": 4,
        "is_trauma": False,
        "emergency_24_7": True,
    }


class FindCareRouteTests(unittest.TestCase):
    def setUp(self):
        self.app = create_map_emergency_app()
        self.client = self.app.test_client()

    def test_find_care_route_is_registered_on_map_blueprint(self):
        rules = {rule.rule: rule.endpoint for rule in self.app.url_map.iter_rules()}
        self.assertEqual(rules["/find-care"], "map.find_care")
        self.assertEqual(rules["/hospitalsearch"], "map.hospital_search")
        self.assertEqual(rules["/emergencyfinder"], "emergency.emergency_finder")

    @patch("app.models.facility_model.FacilityModel.search_hospitals")
    def test_find_care_hospitals_mode_renders_directory_with_tabs(self, search):
        search.return_value = [
            {
                "id": "hospital-7",
                "name": "Om Hospital",
                "category": "specialty",
                "categoryLabel": "Specialty Hospital",
                "city": "Kathmandu",
                "address": "Chabahil",
                "hours_text": "Open 24 hours",
                "open_24_7": True,
            }
        ]

        response = self.client.get("/find-care?mode=hospitals")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('id="mlSearchForm"', html)
        self.assertIn('action="/find-care"', html)
        self.assertIn('href="/find-care?mode=hospitals"', html)
        self.assertIn('href="/find-care?mode=emergency"', html)
        self.assertIn('href="/find-care?mode=trauma"', html)
        self.assertRegex(
            html,
            r'class="find-care-tab is-active"[^>]*>\s*<i[^>]*></i>\s*'
            r'<span>Find Hospitals</span>',
        )
        self.assertIn("js/hospitalsearch.js", html)
        self.assertIn("css/hospitalsearch.css", html)
        search.assert_called_once_with()

    @patch("app.models.facility_model.FacilityModel.search_hospitals")
    def test_find_care_legacy_hospital_url_uses_the_same_view(self, search):
        search.return_value = []

        response = self.client.get("/hospitalsearch")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("find-care-tabs", html)
        self.assertIn('action="/hospitalsearch"', html)
        self.assertIn('name="mode" value="hospitals"', html)
        self.assertIn(
            'href="/find-care" class="menu-link active" aria-current="page"', html
        )

    @patch("app.models.facility_model.FacilityModel.get_all")
    def test_find_care_emergency_mode_uses_location_and_live_status(self, get_all):
        get_all.return_value = [_hospital_row()]

        response = self.client.get(
            "/find-care?mode=emergency&lat=27.7&lng=85.3&radius=5&sort=name"
        )

        self.assertEqual(response.status_code, 200)
        get_all.assert_called_once_with(
            radius_km=5,
            sort="name",
            latitude=27.7,
            longitude=85.3,
        )
        html = response.get_data(as_text=True)
        self.assertIn('id="finderFilterForm"', html)
        self.assertIn('action="/find-care"', html)
        self.assertIn('name="mode" value="emergency"', html)
        self.assertIn('name="lat" id="finderLat" value="27.7"', html)
        self.assertIn("Sorted by name (A–Z)", html)
        self.assertIn("1 facility nearby", html)
        self.assertIn("js/emergency-finder.js", html)
        self.assertRegex(
            html,
            r'class="find-care-tab is-active"[^>]*>\s*<i[^>]*></i>\s*'
            r'<span>Emergency Finder</span>',
        )

    @patch("app.models.facility_model.FacilityModel.get_all")
    def test_find_care_trauma_mode_shows_only_trauma_centers(self, get_all):
        get_all.return_value = [_hospital_row(), _trauma_row()]

        response = self.client.get("/find-care?mode=trauma")

        self.assertEqual(response.status_code, 200)
        get_all.assert_called_once_with(
            radius_km=None,
            sort="distance",
            latitude=27.7172,
            longitude=85.324,
        )
        html = response.get_data(as_text=True)
        self.assertIn("Bir Trauma Unit", html)
        self.assertNotIn("Norvic Hospital", html)
        self.assertIn("1 trauma center nearby", html)
        self.assertIn("Trauma Centers", html)
        self.assertRegex(
            html,
            r'class="find-care-tab is-active"[^>]*>\s*<i[^>]*></i>\s*'
            r'<span>Trauma Centers</span>',
        )
        self.assertIn("js/emergency-finder.js", html)

    @patch("app.models.facility_model.FacilityModel.search_hospitals")
    def test_find_care_unknown_mode_falls_back_to_hospitals(self, search):
        search.return_value = []

        response = self.client.get("/find-care?mode=unknown")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('id="mlSearchForm"', html)
        self.assertRegex(
            html,
            r'class="find-care-tab is-active"[^>]*>\s*<i[^>]*></i>\s*'
            r'<span>Find Hospitals</span>',
        )


if __name__ == "__main__":
    unittest.main()
