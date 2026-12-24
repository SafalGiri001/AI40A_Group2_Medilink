import unittest

from tests.map_emergency_helpers import ROOT, create_map_emergency_app


class NavigationFlowTests(unittest.TestCase):
    def setUp(self):
        self.app = create_map_emergency_app()
        self.client = self.app.test_client()

    def test_map_page_renders_route_badge_and_mode_chips(self):
        response = self.client.get("/map")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        for snippet in (
            'id="routeBadge"',
            'id="routeBadgeModes"',
            'aria-label="Travel mode"',
            "Calculating route…",
        ):
            self.assertIn(snippet, html)

    def test_map_script_wires_directions_endpoint_with_loading_state(self):
        script = (ROOT / "app" / "static" / "js" / "map.js").read_text(encoding="utf-8")
        for snippet in (
            "/api/directions?${params.toString()}",
            "Calculating route…",
        ):
            self.assertIn(snippet, script)


if __name__ == "__main__":
    unittest.main()
