import io
import json
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from flask import Flask

from app.controllers import map_controller
from app.controllers.map_controller import MapController


ROOT = Path(__file__).resolve().parents[1]


OSRM_PAYLOAD = {
    "code": "Ok",
    "routes": [
        {
            "distance": 15583.5,
            "duration": 954,
            "geometry": {
                "type": "LineString",
                "coordinates": [[85.324, 27.7172], [85.429, 27.671]],
            },
        }
    ],
}

ORS_PAYLOAD = {
    "features": [
        {
            "properties": {"summary": {"distance": 1200, "duration": 900}},
            "geometry": {
                "type": "LineString",
                "coordinates": [[85.324, 27.7172], [85.429, 27.671]],
            },
        }
    ]
}


class MapDirectionsApiTests(unittest.TestCase):
    def setUp(self):
        self.app = Flask("medilink-map-directions-tests")
        with patch("app.controllers.map_controller.FacilityModel"), patch(
            "app.controllers.map_controller.TraumaCenterModel"
        ):
            self.controller = MapController()
        self.app.add_url_rule(
            "/api/directions",
            "directions",
            self.controller.directions,
            methods=["GET"],
        )
        self.client = self.app.test_client()

    def test_rejects_unknown_mode_and_bad_coordinates(self):
        response = self.client.get(
            "/api/directions?from=27.7172,85.3240&to=27.6710,85.4290&mode=flying"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["mode"], "flying")

        response = self.client.get(
            "/api/directions?from=not-a-coordinate&to=27.6710,85.4290&mode=car"
        )
        self.assertEqual(response.status_code, 400)

        response = self.client.get("/api/directions?to=27.6710,85.4290&mode=car")
        self.assertEqual(response.status_code, 400)

    def test_osrm_uses_three_profiles_and_lng_lat_coordinate_order(self):
        expected = {
            "walking": ("routed-foot", 954.0),
            "bike": ("routed-bike", 1097.1),
            "car": ("routed-car", 2385.0),
        }

        for mode, (profile, adjusted_duration) in expected.items():
            with self.subTest(mode=mode), patch.object(
                map_controller, "_fetch_json", return_value=OSRM_PAYLOAD
            ) as fetch_json, patch.object(map_controller.config, "OPENROUTE_API_KEY", ""):
                response = self.client.get(
                    "/api/directions"
                    f"?from=27.7172,85.3240&to=27.6710,85.4290&mode={mode}"
                )

                self.assertEqual(response.status_code, 200)
                body = response.get_json()
                self.assertEqual(body["mode"], mode)
                self.assertEqual(body["provider"], "osrm")
                self.assertEqual(body["profile"], profile)
                self.assertEqual(body["distance_m"], 15583.5)
                self.assertEqual(body["base_duration_s"], 954.0)
                self.assertAlmostEqual(body["duration_s"], adjusted_duration)
                self.assertEqual(body["raw"], {
                    "distance": 15583.5,
                    "duration": 954.0,
                    "mode": mode,
                })
                self.assertEqual(
                    body["coordinates"], [[27.7172, 85.324], [27.671, 85.429]]
                )

                url = fetch_json.call_args.args[0]
                self.assertIn(
                    f"routing.openstreetmap.de/{profile}/route/v1/driving/"
                    "85.324,27.7172;85.429,27.671",
                    url,
                )
                self.assertIn("overview=full", url)
                self.assertIn("geometries=geojson", url)

    def test_traffic_factors_are_distinct_and_keep_walking_fastest_to_walk(self):
        self.assertEqual(map_controller.KATHMANDU_WALKING_TRAFFIC_FACTOR, 1.0)
        self.assertGreater(
            map_controller.KATHMANDU_BIKE_TRAFFIC_FACTOR,
            map_controller.KATHMANDU_WALKING_TRAFFIC_FACTOR,
        )
        self.assertGreater(
            map_controller.KATHMANDU_CAR_TRAFFIC_FACTOR,
            map_controller.KATHMANDU_BIKE_TRAFFIC_FACTOR,
        )

    def test_openrouteservice_uses_profile_and_bearer_key(self):
        expected = {
            "walking": ("foot-walking", 900.0),
            "bike": ("cycling-regular", 1035.0),
            "car": ("driving-car", 2250.0),
        }

        for mode, (profile, adjusted_duration) in expected.items():
            with self.subTest(mode=mode), patch.object(
                map_controller, "_fetch_json", return_value=ORS_PAYLOAD
            ) as fetch_json, patch.object(
                map_controller.config, "OPENROUTE_API_KEY", "test-key"
            ):
                response = self.client.get(
                    "/api/directions"
                    f"?from=27.7172,85.3240&to=27.6710,85.4290&mode={mode}"
                )

                self.assertEqual(response.status_code, 200)
                body = response.get_json()
                self.assertEqual(body["provider"], "openrouteservice")
                self.assertEqual(body["profile"], profile)
                self.assertEqual(body["distance_m"], 1200.0)
                self.assertEqual(body["base_duration_s"], 900.0)
                self.assertAlmostEqual(body["duration_s"], adjusted_duration)
                self.assertEqual(
                    body["coordinates"], [[27.7172, 85.324], [27.671, 85.429]]
                )

                args, kwargs = fetch_json.call_args
                self.assertEqual(
                    args[0],
                    f"https://api.openrouteservice.org/v2/directions/{profile}",
                )
                self.assertEqual(kwargs["headers"]["Authorization"], "test-key")
                sent_body = json.loads(kwargs["data"].decode("utf-8"))
                self.assertEqual(
                    sent_body["coordinates"],
                    [[85.324, 27.7172], [85.429, 27.671]],
                )

    def test_unavailable_routes_return_404(self):
        with patch.object(
            map_controller,
            "_fetch_json",
            return_value={"code": "NoRoute", "routes": []},
        ), patch.object(map_controller.config, "OPENROUTE_API_KEY", ""):
            response = self.client.get(
                "/api/directions?from=27.7172,85.3240&to=27.6710,85.4290&mode=walking"
            )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json()["mode"], "walking")
        self.assertIn("No route available", response.get_json()["error"])

    def test_provider_client_error_is_unavailable_and_server_error_is_502(self):
        with patch.object(
            map_controller,
            "_fetch_json",
            side_effect=urllib.error.HTTPError(
                "https://routing.example", 400, "Bad Request", {}, io.BytesIO(b"")
            ),
        ), patch.object(map_controller.config, "OPENROUTE_API_KEY", ""):
            response = self.client.get(
                "/api/directions?from=27.7172,85.3240&to=27.6710,85.4290&mode=bike"
            )

        self.assertEqual(response.status_code, 404)

        with patch.object(
            map_controller,
            "_fetch_json",
            side_effect=urllib.error.HTTPError(
                "https://routing.example", 500, "Server Error", {}, io.BytesIO(b"")
            ),
        ), patch.object(map_controller.config, "OPENROUTE_API_KEY", ""):
            response = self.client.get(
                "/api/directions?from=27.7172,85.3240&to=27.6710,85.4290&mode=car"
            )

        self.assertEqual(response.status_code, 502)


class MapDirectionsMarkupTests(unittest.TestCase):
    def test_map_page_renders_mode_chips_and_drops_routing_machine(self):
        html = (ROOT / "app" / "templates" / "map.html").read_text(encoding="utf-8")
        self.assertIn('id="routeBadgeModes"', html)
        self.assertNotIn("leaflet-routing-machine", html)

    def test_map_script_fetches_directions_per_mode_with_loading_and_errors(self):
        script = (ROOT / "app" / "static" / "js" / "map.js").read_text(encoding="utf-8")
        for snippet in (
            'id: "walking"',
            'id: "bike"',
            'id: "car"',
            'DEFAULT_TRAVEL_MODE = "car"',
            "/api/directions",
            "AbortController",
            "L.polyline",
            "Not available",
            "Calculating route…",
            "Loading…",
            '[MediLink directions] raw routing API response',
            "routeFacility = null",
        ):
            self.assertIn(snippet, script)
        self.assertNotIn("L.Routing", script)

    def test_shared_formatters_use_required_time_and_distance_units(self):
        script = (ROOT / "app" / "static" / "js" / "base.js").read_text(encoding="utf-8")
        self.assertIn("formatDistance(meters)", script)
        self.assertIn("value < 1000", script)
        self.assertIn("Math.round(value)} m", script)
        self.assertIn("toFixed(1)} km", script)
        self.assertIn("${hours} h ${remMins} min", script)
        self.assertNotIn(" hr ", script)

    def test_mode_chip_styles_exist(self):
        styles = (ROOT / "app" / "static" / "css" / "map.css").read_text(encoding="utf-8")
        for selector in (".route-mode-chips", ".route-mode-chip.active", ".detail-route-head"):
            self.assertIn(selector, styles)

    def test_map_page_uses_shared_layout_and_keeps_leaflet_below_portal_chrome(self):
        html = (ROOT / "app" / "templates" / "map.html").read_text(encoding="utf-8")
        self.assertTrue(html.startswith('{% extends "base.html" %}'))
        self.assertIn("{% set portal_layout = true %}", html)
        self.assertIn('id="map-view"', html)
        self.assertIn('class="page-shell"', html)
        self.assertNotIn("portal_base.html", html)

        styles = (ROOT / "app" / "static" / "css" / "map.css").read_text(encoding="utf-8")
        self.assertIn(".top-header {", styles)
        self.assertIn("z-index: 1100;", styles)
        self.assertIn("z-index: 1;", styles)
        self.assertLess(styles.index("z-index: 1100;"), styles.index("z-index: 1;"))


if __name__ == "__main__":
    unittest.main()
