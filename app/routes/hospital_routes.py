from app.controllers import HospitalController
from app.routes import BaseRoutes


class HospitalRoutes(BaseRoutes):
    blueprint_name = "hospital"
    controller_class = HospitalController

    def register(self):
        self.bp.add_url_rule(
            "/hospitalprofile",
            "profile",
            self.controller.hospital_profile,
        )
        self.bp.add_url_rule(
            "/hospitalprofile/<int:hospital_id>",
            "profile_by_id",
            self.controller.hospital_profile,
        )
        self.bp.add_url_rule(
            "/hospitalprofile/trauma/<int:trauma_id>",
            "profile_trauma",
            self.controller.trauma_profile,
        )
