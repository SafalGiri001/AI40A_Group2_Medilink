import json
import os
import ssl
import urllib.error
import urllib.request

from flask import current_app, jsonify, render_template, request

import config
from app.controllers import BaseController
from app.models import FacilityModel, TraumaCenterModel

# Raw routing times assume free-flow traffic, which overstates speeds in the
# Kathmandu valley. Keep these named so they can be tuned independently.
KATHMANDU_WALKING_TRAFFIC_FACTOR = 1.0
KATHMANDU_BIKE_TRAFFIC_FACTOR = 1.15
KATHMANDU_CAR_TRAFFIC_FACTOR = 2.5

ROUTE_MODES = {
    "walking": {
        "ors_profile": "foot-walking",
        "osrm_profile": "routed-foot",
        "osrm_url": lambda: config.OSRM_WALK_URL,
        "traffic_factor": KATHMANDU_WALKING_TRAFFIC_FACTOR,
    },
    "bike": {
        "ors_profile": "cycling-regular",
        "osrm_profile": "routed-bike",
        "osrm_url": lambda: config.OSRM_BIKE_URL,
        "traffic_factor": KATHMANDU_BIKE_TRAFFIC_FACTOR,
    },
    "car": {
        "ors_profile": "driving-car",
        "osrm_profile": "routed-car",
        "osrm_url": lambda: config.OSRM_CAR_URL,
        "traffic_factor": KATHMANDU_CAR_TRAFFIC_FACTOR,
    },
}


class _RouteUnavailable(Exception):
    pass


class MapController(BaseController):
    def __init__(self):
        self.facility_model = FacilityModel()
        self.trauma_center_model = TraumaCenterModel()

    @staticmethod
    def _parse_lat_lng(value):
        if not value:
            return None
        parts = value.split(",")
        if len(parts) != 2:
            return None
        try:
            latitude = float(parts[0])
            longitude = float(parts[1])
        except ValueError:
            return None
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            return None
        return latitude, longitude

    @staticmethod
    def _ssl_context():
        """Use certifi or the OS CA bundle when Python's default store is missing."""
        cafile = None
        try:
            import certifi

            cafile = certifi.where()
        except ImportError:
            defaults = ssl.get_default_verify_paths().cafile
            if not (defaults and os.path.exists(defaults)):
                for candidate in (
                    "/etc/ssl/cert.pem",
                    "/etc/ssl/certs/ca-certificates.crt",
                ):
                    if os.path.exists(candidate):
                        cafile = candidate
                        break
        return ssl.create_default_context(cafile=cafile)

    @staticmethod
    def _fetch_json(url, data=None, headers=None):
        request_headers = {"Accept": "application/json"}
        if headers:
            request_headers.update(headers)
        req = urllib.request.Request(url, data=data, headers=request_headers)
        with urllib.request.urlopen(
            req, timeout=config.ROUTE_REQUEST_TIMEOUT, context=_ssl_context()
        ) as response:
            return json.loads(response.read().decode("utf-8"))

    @staticmethod
    def _extract_osrm_route(payload):
        if payload.get("code") != "Ok" or not payload.get("routes"):
            raise _RouteUnavailable("No route available for this mode.")
        route = payload["routes"][0]
        try:
            distance = float(route["distance"])
            duration = float(route["duration"])
            coordinates = route["geometry"]["coordinates"]
        except (KeyError, TypeError, ValueError) as error:
            raise _RouteUnavailable(
                "Routing engine returned an incomplete route."
            ) from error
        return distance, duration, coordinates

    @staticmethod
    def _extract_ors_route(payload):
        try:
            feature = payload["features"][0]
            summary = feature["properties"]["summary"]
            return (
                float(summary["distance"]),
                float(summary["duration"]),
                feature["geometry"]["coordinates"],
            )
        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise _RouteUnavailable(
                "Routing engine returned an incomplete route."
            ) from error

    def facility_map(self):
        return render_template("map.html")

    def hospital_search(self):
        """Standalone hospital directory served from the canonical tables."""
        keyword = (request.args.get("keyword") or request.args.get("q") or "").strip()
        selected_category = (request.args.get("category") or "").strip().lower()
        selected_city = (request.args.get("city") or "").strip()
        open_24_7 = (request.args.get("open_24_7") or "").strip().lower() in (
            "1",
            "true",
            "yes",
            "on",
        )
        hospitals = self.facility_model.search_hospitals()
        return render_template(
            "hospitalsearch.html",
            hospitals=hospitals,
            cities=("Kathmandu", "Lalitpur", "Bhaktapur"),
            keyword=keyword,
            selected_category=selected_category,
            selected_city=selected_city,
            open_24_7=open_24_7,
        )

    def trauma_centers(self):
        """Trauma centers near a point, each with its distance, nearest first."""
        latitude = request.args.get("lat", type=float)
        longitude = request.args.get("lng", type=float)

        if latitude is None or longitude is None:
            return jsonify({"error": "lat and lng query parameters are required"}), 400

        return jsonify(self.trauma_center_model.nearby(latitude, longitude))

    def directions(self):
        """Return road distance, duration and geometry for one travel mode."""
        mode = (request.args.get("mode") or "car").strip().lower()
        if mode not in ROUTE_MODES:
            return (
                jsonify(
                    {
                        "error": "mode must be one of: walking, bike, car",
                        "mode": mode,
                    }
                ),
                400,
            )

        origin = _parse_lat_lng(request.args.get("from"))
        destination = _parse_lat_lng(request.args.get("to"))
        if origin is None or destination is None:
            return (
                jsonify({"error": "from and to must be lat,lng coordinates"}),
                400,
            )

        mode_config = ROUTE_MODES[mode]
        try:
            if config.OPENROUTE_API_KEY:
                route = self._route_from_ors(origin, destination, mode_config)
                provider = "openrouteservice"
                profile = mode_config["ors_profile"]
            else:
                route = self._route_from_osrm(origin, destination, mode_config)
                provider = "osrm"
                profile = mode_config["osrm_profile"]
        except _RouteUnavailable as error:
            return jsonify({"error": str(error), "mode": mode}), 404
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
            current_app.logger.warning("Directions request failed: %s", error)
            return jsonify({"error": "Routing service unavailable", "mode": mode}), 502

        distance, raw_duration, coordinates = route
        factor = mode_config["traffic_factor"]
        duration = round(raw_duration * factor, 1)
        distance = round(distance, 1)
        payload = {
            "mode": mode,
            "provider": provider,
            "profile": profile,
            "distance_m": distance,
            "duration_s": duration,
            "base_duration_s": round(raw_duration, 1),
            "traffic_factor": factor,
            "coordinates": [
                [round(float(lng_lat[1]), 6), round(float(lng_lat[0]), 6)]
                for lng_lat in coordinates
                if len(lng_lat) >= 2
            ],
            "raw": {
                "distance": distance,
                "duration": round(raw_duration, 1),
                "mode": mode,
            },
        }
        current_app.logger.info(
            "Directions mode=%s provider=%s distance_m=%s raw_duration_s=%s duration_s=%s",
            mode,
            provider,
            payload["distance_m"],
            payload["raw"]["duration"],
            payload["duration_s"],
        )
        return jsonify(payload)

    @staticmethod
    def _route_from_osrm(origin, destination, mode_config):
        origin_lng_lat = f"{origin[1]},{origin[0]}"
        dest_lng_lat = f"{destination[1]},{destination[0]}"
        url = (
            f"{mode_config['osrm_url']()}/{origin_lng_lat};{dest_lng_lat}"
            "?overview=full&geometries=geojson&steps=false&alternatives=false"
        )
        try:
            payload = _fetch_json(url)
        except urllib.error.HTTPError as error:
            if 400 <= error.code < 500:
                raise _RouteUnavailable("No route available for this mode.") from error
            raise
        return _extract_osrm_route(payload)

    @staticmethod
    def _route_from_ors(origin, destination, mode_config):
        url = f"{config.OPENROUTE_DIRECTIONS_URL}/{mode_config['ors_profile']}"
        body = json.dumps(
            {
                "coordinates": [
                    [origin[1], origin[0]],
                    [destination[1], destination[0]],
                ],
                "instructions": False,
            }
        ).encode("utf-8")
        headers = {
            "Authorization": config.OPENROUTE_API_KEY,
            "Content-Type": "application/json",
            "Accept": "application/json, application/geo+json",
        }
        try:
            payload = _fetch_json(url, data=body, headers=headers)
        except urllib.error.HTTPError as error:
            if 400 <= error.code < 500 and error.code != 429:
                raise _RouteUnavailable("No route available for this mode.") from error
            raise
        return _extract_ors_route(payload)

    def api_facilities(self):
        """US14 — map facilities served from the database, not hardcoded JS."""
        open_now = request.args.get("openNow", "").strip().lower() in (
            "1",
            "true",
            "yes",
        )
        facilities = self.facility_model.find_all_facilities(
            request.args.get("type", ""),
            request.args.get("city", ""),
            q=request.args.get("q", ""),
            open_now=open_now,
        )
        return jsonify({"facilities": facilities, "count": len(facilities)})

    def api_hospital_search(self):
        """US16 — hospital directory search with query and filter parameters."""
        open24 = request.args.get("open24", "0").strip().lower() in ("1", "true", "yes")
        hospitals = self.facility_model.search_hospitals(
            q=request.args.get("q", ""),
            category=request.args.get("category", ""),
            city=request.args.get("city", ""),
            open24=open24,
        )
        return jsonify({"hospitals": hospitals}), 200


_parse_lat_lng = MapController._parse_lat_lng
_ssl_context = MapController._ssl_context
_fetch_json = MapController._fetch_json
_extract_osrm_route = MapController._extract_osrm_route
_extract_ors_route = MapController._extract_ors_route
