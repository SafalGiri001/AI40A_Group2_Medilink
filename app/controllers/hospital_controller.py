from flask import abort, render_template

from app.controllers.base_controller import BaseController
from app.models.hospital_model import HospitalModel


class HospitalController(BaseController):
    def __init__(self):
        pass

    def hospital_profile(self, hospital_id=None):
        hospital = (
            HospitalModel.get_by_id(hospital_id)
            if hospital_id is not None
            else HospitalModel.get_default()
        )
        if hospital is None:
            abort(404)
        if (hospital.get("facility_type") or "").strip().lower() == "pharmacy":
            abort(404)

        return render_template(
            "hospitalprofile.html",
            hospital=hospital,
            departments=hospital["departments"],
            facilities=hospital["facilities"],
        )

    def trauma_profile(self, trauma_id):
        hospital = HospitalModel.get_trauma_by_id(trauma_id)
        if hospital is None:
            abort(404)

        return render_template(
            "hospitalprofile.html",
            hospital=hospital,
            departments=hospital["departments"],
            facilities=hospital["facilities"],
        )
