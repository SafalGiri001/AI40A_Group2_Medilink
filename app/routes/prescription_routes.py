from flask import Blueprint

from app.controllers.prescription_controller import PrescriptionController


class PrescriptionRoutes:
    def __init__(self):
        self.bp = Blueprint("prescriptions", __name__)
        self.controller = PrescriptionController()

    def register(self):
        self.bp.add_url_rule(
            "/prescription-checker",
            "checker",
            self.controller.checker,
        )
        self.bp.add_url_rule(
            "/api/prescriptions/check",
            "check",
            self.controller.api_check,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/api/prescriptions/check/override",
            "override",
            self.controller.api_override,
            methods=["POST"],
        )
