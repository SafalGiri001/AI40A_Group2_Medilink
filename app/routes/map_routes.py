from flask import Blueprint
from app.controllers.map_controller import MapController


class MapRoutes:

    def __init__(self):
        self.bp = Blueprint("map", __name__)
        self.controller = MapController()

    def register(self):
        self.bp.add_url_rule("/map", "facility_map", self.controller.facility_map)
        self.bp.add_url_rule("/find-care", "find_care", self.controller.find_care)
        self.bp.add_url_rule(
            "/hospitalsearch", "hospital_search", self.controller.hospital_search
        )
        self.bp.add_url_rule(
            "/api/trauma-centers", "trauma_centers", self.controller.trauma_centers
        )
        self.bp.add_url_rule(
            "/api/facilities", "api_facilities", self.controller.api_facilities
        )
        self.bp.add_url_rule(
            "/api/directions",
            "directions",
            self.controller.directions,
            methods=["GET"],
        )
        self.bp.add_url_rule(
            "/api/hospitals/search",
            "api_hospital_search",
            self.controller.api_hospital_search,
            methods=["GET"],
        )
