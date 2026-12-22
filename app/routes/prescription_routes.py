from app.controllers import PrescriptionController
from app.routes import BaseRoutes


class PrescriptionRoutes(BaseRoutes):
    blueprint_name = "prescriptions"
    controller_class = PrescriptionController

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
