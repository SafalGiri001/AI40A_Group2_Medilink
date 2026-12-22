from app.controllers import PrescriptionRecordsController
from app.routes import BaseRoutes


class PrescriptionRecordsRoutes(BaseRoutes):
    blueprint_name = "prescription_records"
    controller_class = PrescriptionRecordsController

    def register(self):
        self.bp.add_url_rule(
            "/prescriptions",
            "dashboard",
            self.controller.dashboard,
        )
        self.bp.add_url_rule(
            "/prescriptions/upload",
            "upload",
            self.controller.upload,
            methods=["GET", "POST"],
        )
        self.bp.add_url_rule(
            "/prescriptions/<int:prescription_id>",
            "details",
            self.controller.details,
        )
        self.bp.add_url_rule(
            "/prescriptions/<int:prescription_id>/edit",
            "edit",
            self.controller.edit,
            methods=["GET", "POST"],
        )
        self.bp.add_url_rule(
            "/prescriptions/<int:prescription_id>/delete",
            "delete",
            self.controller.delete,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/prescriptions/<int:prescription_id>/document",
            "document",
            self.controller.document,
        )
