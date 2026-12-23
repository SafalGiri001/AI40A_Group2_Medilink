import unittest
from unittest.mock import patch

from tests.map_emergency_helpers import ROOT, create_map_emergency_app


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

    @patch("app.controllers.map_controller.FacilityModel.search_hospitals")
    def test_hospital_search_embeds_trauma_rows_for_the_directory(self, search):
        search.return_value = [
            {
                "id": "trauma-19",
                "name": "Alka Hospital",
                "category": "trauma",
                "category_label": "Trauma Center",
                "city": "Lalitpur",
                "address": "Jawalakhel, Lalitpur",
                "lat": 27.674594,
                "lng": 85.315102,
            }
        ]
        response = self.client.get("/hospitalsearch")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('id="mlHospitals"', html)
        self.assertIn('"id": "trauma-19"', html)
        self.assertIn('value="trauma"', html)
        self.assertIn('id="mlProfileLink"', html)

    def test_hospital_search_script_builds_hospital_and_trauma_profile_links(self):
        script = (
            ROOT / "app" / "static" / "js" / "hospitalsearch.js"
        ).read_text(encoding="utf-8")
        for snippet in (
            "function profileHref(h)",
            r"^hospital-(\d+)$",
            r"^trauma-(\d+)$",
            "`${base}${hospitalMatch[1]}`",
            "`${base}trauma/${traumaMatch[1]}`",
            "return traumaMatch ?",
            'profileLink.classList.remove("is-hidden")',
        ):
            self.assertIn(snippet, script)


if __name__ == "__main__":
    unittest.main()
