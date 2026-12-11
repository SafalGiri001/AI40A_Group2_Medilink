from flask import jsonify, render_template, request

from app.controllers.base_controller import BaseController
from app.models.emergency_contact_model import EmergencyContactModel

from app.models.facility_model import FacilityModel


class EmergencyController(BaseController):
    def __init__(self):
        pass

    def emergency_contact(self):
        return render_template("emergency-contact.html")

    def emergency_support(self):
        return render_template("emergency-support.html")

    def api_contacts(self):
        return jsonify(EmergencyContactModel.grouped())

    def emergency_finder(self):
        radius = request.args.get("radius", type=int)
        sort = request.args.get("sort", "distance")
        latitude = request.args.get("lat", type=float)
        longitude = request.args.get("lng", type=float)
        if radius not in (None, 5, 10, 20):
            radius = None
        if sort not in ("distance", "name"):
            sort = "distance"

        hospitals = FacilityModel.get_all(
            radius_km=radius,
            sort=sort,
            latitude=latitude if latitude is not None else 27.7172,
            longitude=longitude if longitude is not None else 85.3240,
        )
        return render_template(
            "emergencyfinder.html",
            hospitals=hospitals,
            radius=radius,
            sort=sort,
        )
