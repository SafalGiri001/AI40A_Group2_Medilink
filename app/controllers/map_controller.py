from flask import jsonify, render_template, request

from app.controllers.base_controller import BaseController
from app.models.trauma_center_model import TraumaCenterModel


class MapController(BaseController):
    def __init__(self):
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
