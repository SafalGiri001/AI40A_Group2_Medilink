from flask import jsonify, render_template, request
from app.models.facility_model import FacilityModel


class MapController:
    def __init__(self):
        self.facility_model = FacilityModel()

    def facility_map(self):
        return render_template("map.html")

    def hospital_search(self):
        return render_template("hospitalsearch.html")

    def api_hospital_search(self):
        q = request.args.get("q", "")
        category = request.args.get("category", "")
        city = request.args.get("city", "")
        open24 = request.args.get("open24", "0").strip().lower() in ("1", "true", "yes")
        try:
            hospitals = self.facility_model.search_hospitals(
                q=q, category=category, city=city, open24=open24
            )
            return jsonify({"hospitals": hospitals}), 200
        except Exception as exc:
            return jsonify({"error": str(exc), "hospitals": []}), 500