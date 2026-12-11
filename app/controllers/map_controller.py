from flask import jsonify, render_template, request

from app.controllers.base_controller import BaseController
from app.models.facility_model import FacilityModel


class MapController(BaseController):
    def __init__(self):
        self.facility_model = FacilityModel()

    def facility_map(self):
        return render_template("map.html")

    def api_facilities(self):
        """US14 — map facilities served from the database, not hardcoded JS."""
        facilities = self.facility_model.find_all_facilities(
            request.args.get("type", "")
        )
        return jsonify({"facilities": facilities, "count": len(facilities)})
