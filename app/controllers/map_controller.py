from flask import jsonify, render_template, request

from app.controllers.base_controller import BaseController
from app.models.facility_model import FacilityModel
from app.models.trauma_center_model import TraumaCenterModel


class MapController(BaseController):
    def __init__(self):
        self.facility_model = FacilityModel()
        self.trauma_center_model = TraumaCenterModel()

    def facility_map(self):
        return render_template("map.html")

    def trauma_centers(self):
        """Trauma centers near a point, each with its distance, nearest first."""
        latitude = request.args.get("lat", type=float)
        longitude = request.args.get("lng", type=float)

        if latitude is None or longitude is None:
            return jsonify({"error": "lat and lng query parameters are required"}), 400

        return jsonify(self.trauma_center_model.nearby(latitude, longitude))

    def api_facilities(self):
        """US14 — map facilities served from the database, not hardcoded JS."""
        facilities = self.facility_model.find_all_facilities(
            request.args.get("type", "")
        )
        return jsonify({"facilities": facilities, "count": len(facilities)})
