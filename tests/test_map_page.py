import unittest
from unittest.mock import patch

from app.controllers import map_controller
from tests.map_emergency_helpers import ROOT, create_map_emergency_app


class MapPageFlowTests(unittest.TestCase):
    def setUp(self):
        self.app = create_map_emergency_app()
        self.client = self.app.test_client()

    def test_map_page_renders_filters_and_proximity_controls(self):
        response = self.client.get("/map")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        for snippet in (
            'id="facilityMap"',
            'id="facilitySearch"',
            'id="openNowToggle"',
            'id="proximityToggle"',
            'id="radiusSlider"',
            'id="locateBtn"',
            'data-type="trauma"',
            "js/map.js",
        ):
            self.assertIn(snippet, html)

    def test_map_script_wires_facilities_endpoint(self):
        script = (ROOT / "app" / "static" / "js" / "map.js").read_text(encoding="utf-8")
        self.assertIn("/api/facilities", script)

    @patch.object(map_controller.FacilityModel, "find_all_facilities")
    def test_facilities_api_passes_map_filters_to_model(self, find_all):
        find_all.return_value = [
            {"id": "trauma-1", "name": "Bir Hospital", "tags": ["hospital", "trauma"]}
        ]
        response = self.client.get(
            "/api/facilities?type=trauma&city=Kathmandu&q=bir&openNow=1"
        )
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["count"], 1)
        args, kwargs = find_all.call_args
        self.assertEqual(args, ("trauma", "Kathmandu"))
        self.assertEqual(kwargs, {"q": "bir", "open_now": True})


if __name__ == "__main__":
    unittest.main()
