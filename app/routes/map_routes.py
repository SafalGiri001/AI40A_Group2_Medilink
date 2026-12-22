from app.controllers import MapController
from app.routes import BaseRoutes


class MapRoutes(BaseRoutes):
    blueprint_name = "map"
    controller_class = MapController

    def register(self):
        self.bp.add_url_rule("/map", "facility_map", self.controller.facility_map)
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
