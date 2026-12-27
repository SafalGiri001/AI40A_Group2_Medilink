import unittest
from unittest.mock import patch

from tests.map_emergency_helpers import create_map_emergency_app


def _facility_row(
    record_id,
    name,
    category,
    *,
    emergency_available=True,
    hours_text="Open 24 hours",
    city="Kathmandu",
    address="Kathmandu",
    specialty="General Medicine",
    services_summary="Emergency, Diagnostics",
    latitude=27.7172,
    longitude=85.3240,
):
    return {
        "id": f"{'trauma' if category == 'trauma' else 'hospital'}-{record_id}",
        "name": name,
        "category": category,
        "category_label": {
            "general": "General Hospital",
            "specialty": "Specialty Hospital",
            "trauma": "Trauma Center",
            "pharmacy": "Pharmacy",
        }[category],
        "tags": [category],
        "specialty": specialty,
        "services_summary": services_summary,
        "city": city,
        "address": address,
        "phone": "+977-01-1234567",
        "hours_text": hours_text,
        "open_24_7": "24" in hours_text,
        "emergency_available": 1 if emergency_available else 0,
        "emergency_available_flag": emergency_available,
        "emergency_24_7": 1 if category == "trauma" and emergency_available else 0,
        "trauma_level": "General Emergency Trauma" if category == "trauma" else "",
        "lat": latitude,
        "lng": longitude,
    }


def _sample_rows():
    return [
        _facility_row(
            7,
            "Om Hospital",
            "specialty",
            specialty="Cardiology",
            address="Chabahil, Kathmandu",
        ),
        _facility_row(
            8,
            "Community Clinic",
            "general",
            emergency_available=False,
            hours_text="Sun-Fri, 9:00 AM - 5:00 PM",
            services_summary="General Medicine",
        ),
        _facility_row(
            53,
            "Bir Trauma Unit",
            "trauma",
            address="Mahaboudha, Kathmandu",
            specialty="Emergency care",
            services_summary="",
        ),
        _facility_row(
            11,
            "Seven To Seven Pharmacy",
            "pharmacy",
            emergency_available=True,
            specialty="Pharmacy",
            services_summary="",
        ),
    ]


class FindCareRouteTests(unittest.TestCase):
    def setUp(self):
        self.app = create_map_emergency_app()
        self.client = self.app.test_client()

    def test_find_care_route_is_registered_on_map_blueprint(self):
        rules = {rule.rule: rule.endpoint for rule in self.app.url_map.iter_rules()}
        self.assertEqual(rules["/find-care"], "map.find_care")
        self.assertEqual(rules["/hospitalsearch"], "map.hospital_search")
        self.assertEqual(rules["/emergencyfinder"], "emergency.emergency_finder")

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_find_care_defaults_to_all_with_four_filter_options(self, search):
        search.return_value = _sample_rows()

        response = self.client.get("/find-care")

        self.assertEqual(response.status_code, 200)
        search.assert_called_once_with(q="", city="", open24=False)
        html = response.get_data(as_text=True)
        self.assertIn('id="finderFilterForm"', html)
        self.assertIn('action="/find-care"', html)
        self.assertIn('id="careTypePicker"', html)
        self.assertIn('class="care-picker"', html)
        self.assertIn('name="type" value="all"', html)
        for label in ("All", "Find Hospital", "Emergency Finder", "Trauma Center"):
            self.assertIn(f'<span class="care-picker-option-label">{label}</span>', html)
        self.assertIn('class="finder-head"', html)
        self.assertIn('class="page-header"', html)
        self.assertLess(html.index('class="finder-head"'), html.index('id="finderLive"'))
        self.assertLess(html.index('class="finder-head"'), html.index('id="finderFilterForm"'))
        self.assertLess(html.index('class="page-header"'), html.index('id="finderLive"'))
        self.assertIn('class="finder-head-copy"', html)
        self.assertNotIn('class="card emergency-alert"', html)
        self.assertNotIn("Emergency contacts", html)
        self.assertNotIn('name="radius"', html)
        self.assertNotIn("Search radius", html)
        self.assertRegex(
            html,
            r'class="care-picker-option is-active"[^>]*data-care-type="all"',
        )
        self.assertIn(
            'data-care-type="all"', html
        )
        for count_marker in (
            'data-care-type="all"',
            'data-care-type="hospital"',
            'data-care-type="emergency"',
            'data-care-type="trauma"',
        ):
            self.assertIn(count_marker, html)
        self.assertIn("4 facilities", html)
        for name in (
            "Om Hospital",
            "Community Clinic",
            "Bir Trauma Unit",
            "Seven To Seven Pharmacy",
        ):
            self.assertIn(name, html)
        self.assertIn('href="/hospitalprofile/7"', html)
        self.assertIn('href="/hospitalprofile/trauma/53"', html)
        self.assertIn('href="/hospitalprofile/11"', html)
        self.assertIn("View profile", html)
        self.assertIn("View pharmacy profile", html)
        self.assertNotIn("Reset filters", html)

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_hospitals_option_only_renders_hospitals(self, search):
        search.return_value = _sample_rows()

        response = self.client.get("/find-care?type=hospital")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('name="type" value="hospital"', html)
        self.assertRegex(
            html,
            r'class="care-picker-option is-active"[^>]*data-care-type="hospital"',
        )
        self.assertIn("2 hospitals", html)
        self.assertIn("Om Hospital", html)
        self.assertIn("Community Clinic", html)
        self.assertNotIn("Bir Trauma Unit", html)
        self.assertNotIn("Seven To Seven Pharmacy", html)
        self.assertIn("Chabahil, Kathmandu", html)
        self.assertIn("class=\"facility-emergency\">Emergency care available", html)

    @patch("app.controllers.find_care_controller.is_open_now", return_value=False)
    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_closed_hospitals_still_show_profile_links(self, search, _is_open_now):
        search.return_value = _sample_rows()

        response = self.client.get("/find-care?type=hospital")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("0 of 2 hospitals open now", html)
        self.assertIn("Closed now", html)
        self.assertIn('href="/hospitalprofile/7"', html)
        self.assertIn('href="/hospitalprofile/8"', html)
        self.assertIn("View profile", html)
        self.assertIn("View hospital profile", html)

    @patch("app.controllers.find_care_controller.is_open_now", return_value=False)
    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_closed_pharmacies_still_show_profile_links(self, search, _is_open_now):
        search.return_value = _sample_rows()

        response = self.client.get("/find-care?type=all")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("Closed now", html)
        self.assertIn("Seven To Seven Pharmacy", html)
        self.assertIn('href="/hospitalprofile/11"', html)
        self.assertIn("View pharmacy profile", html)

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_emergency_option_only_renders_emergency_capable_care(self, search):
        search.return_value = _sample_rows()

        response = self.client.get("/find-care?type=emergency")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('name="type" value="emergency"', html)
        self.assertRegex(
            html,
            r'class="care-picker-option is-active"[^>]*data-care-type="emergency"',
        )
        self.assertIn("2 emergency facilities", html)
        self.assertIn("Om Hospital", html)
        self.assertIn("Bir Trauma Unit", html)
        self.assertNotIn("Community Clinic", html)
        self.assertNotIn("Seven To Seven Pharmacy", html)

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_trauma_option_only_renders_trauma_centers(self, search):
        search.return_value = _sample_rows()

        response = self.client.get("/find-care?type=trauma")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('name="type" value="trauma"', html)
        self.assertRegex(
            html,
            r'class="care-picker-option is-active"[^>]*data-care-type="trauma"',
        )
        self.assertIn("1 trauma center", html)
        self.assertIn("Bir Trauma Unit", html)
        self.assertIn('href="/hospitalprofile/trauma/53"', html)
        self.assertNotIn("Om Hospital", html)
        self.assertNotIn("Community Clinic", html)
        self.assertNotIn("Seven To Seven Pharmacy", html)

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_tabs_show_category_counts_for_the_current_search(self, search):
        search.return_value = _sample_rows()

        response = self.client.get("/find-care?q=care&city=Kathmandu&open_24_7=1&sort=name")

        self.assertEqual(response.status_code, 200)
        search.assert_called_once_with(q="care", city="Kathmandu", open24=True)
        html = response.get_data(as_text=True)
        for marker in (
            'data-care-type="all"',
            'data-care-type="hospital"',
            'data-care-type="emergency"',
            'data-care-type="trauma"',
            'value="care"',
            'value="Kathmandu" selected',
            'name="open_24_7" value="1" checked',
            'value="name" selected',
        ):
            self.assertIn(marker, html)
        self.assertIn('href="/find-care?type=all"', html)
        self.assertIn(">Reset filters</a>", html)

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_legacy_hospital_url_defaults_to_hospitals(self, search):
        search.return_value = _sample_rows()

        response = self.client.get("/hospitalsearch")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('action="/hospitalsearch"', html)
        self.assertIn('name="type" value="hospital"', html)
        self.assertIn("2 hospitals", html)
        self.assertNotIn("Bir Trauma Unit", html)
        self.assertIn(
            'href="/find-care" class="menu-link active" aria-current="page"', html
        )

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_legacy_emergency_url_defaults_to_emergency(self, search):
        search.return_value = _sample_rows()

        response = self.client.get("/emergencyfinder")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('action="/emergencyfinder"', html)
        self.assertIn('name="type" value="emergency"', html)
        self.assertIn("2 emergency facilities", html)
        self.assertNotIn("Community Clinic", html)
        self.assertNotIn("Seven To Seven Pharmacy", html)

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_mode_aliases_map_to_the_same_filter(self, search):
        search.return_value = _sample_rows()

        response = self.client.get("/find-care?mode=trauma")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertRegex(
            html,
            r'class="care-picker-option is-active"[^>]*data-care-type="trauma"',
        )
        self.assertIn("1 trauma center", html)

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_unknown_type_falls_back_to_all(self, search):
        search.return_value = _sample_rows()

        response = self.client.get("/find-care?type=unknown")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertRegex(
            html,
            r'class="care-picker-option is-active"[^>]*data-care-type="all"',
        )
        self.assertIn("4 facilities", html)

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_facilities_without_coordinates_sort_last_with_unavailable_distance(
        self, search
    ):
        search.return_value = [
            _facility_row(
                99,
                "No Coordinates Clinic",
                "general",
                latitude=None,
                longitude=None,
            ),
            _facility_row(7, "Near Hospital", "specialty"),
        ]

        response = self.client.get("/find-care?type=all")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertLess(html.index("Near Hospital"), html.index("No Coordinates Clinic"))
        self.assertIn("Distance unavailable", html)
        self.assertIn("Location coordinates are not listed", html)
        self.assertIn("Nearest result", html)

    @patch("app.controllers.find_care_controller.FacilityModel.search_hospitals")
    def test_location_and_sort_filters_are_applied(self, search):
        search.return_value = [
            _facility_row(
                7,
                "Near Hospital",
                "specialty",
                latitude=27.7172,
                longitude=85.3240,
            ),
            _facility_row(
                9,
                "Far Hospital",
                "general",
                latitude=27.9,
                longitude=85.5,
            ),
        ]

        response = self.client.get(
            "/find-care?type=hospital&lat=27.7&lng=85.3&sort=name"
        )

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('name="lat" id="finderLat" value="27.7"', html)
        self.assertIn('name="lng" id="finderLng" value="85.3"', html)
        self.assertNotIn('name="radius"', html)
        self.assertIn("Distances from your location", html)
        self.assertIn("Sorted by name (A–Z)", html)
        self.assertIn("2 hospitals", html)
        self.assertIn("Near Hospital", html)
        self.assertIn("Far Hospital", html)
        self.assertLess(html.index("Far Hospital"), html.index("Near Hospital"))


if __name__ == "__main__":
    unittest.main()
