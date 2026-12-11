from flask import Blueprint
from app.controllers.map_controller import MapController


class MapRoutes:

    def __init__(self):
        self.bp = Blueprint("map", __name__)
        self.controller = MapController()

    def register(self):
        self.bp.add_url_rule("/map", "facility_map", self.controller.facility_map)
        self.bp.add_url_rule(
            "/api/trauma-centers", "trauma_centers", self.controller.trauma_centers
        )
