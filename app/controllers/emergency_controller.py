from flask import render_template

from app.models.facility_model import FacilityModel


class EmergencyController:
    def __init__(self):
        pass

    def emergency_contact(self):
        return render_template("emergency-contact.html")

    def emergency_finder(self):
        from flask import request

        radius = request.args.get("radius", type=int)
        sort = request.args.get("sort", "distance")
        if radius not in (None, 5, 10, 20):
            radius = None
        if sort not in ("distance", "name"):
            sort = "distance"

        hospitals = FacilityModel.get_all(radius_km=radius, sort=sort)
        return render_template(
            "emergencyfinder.html",
            hospitals=hospitals,
            radius=radius,
            sort=sort,
        )
