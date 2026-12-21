from flask import Blueprint

from app.controllers.hospital_controller import HospitalController


class HospitalRoutes:
    def __init__(self):
        self.bp = Blueprint("hospital", __name__)
        self.controller = HospitalController()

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
        self.bp.add_url_rule(
            "/api/hospitals/<int:hospital_id>/reviews",
            "create_review",
            self.controller.create_review,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/api/hospitals/<int:hospital_id>/reviews/<int:review_id>",
            "update_review",
            self.controller.update_review,
            methods=["PUT", "PATCH"],
        )
        self.bp.add_url_rule(
            "/api/hospitals/<int:hospital_id>/reviews/<int:review_id>",
            "delete_review",
            self.controller.delete_review,
            methods=["DELETE"],
        )
