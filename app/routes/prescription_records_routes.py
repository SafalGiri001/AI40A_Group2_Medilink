from flask import Blueprint

from app.controllers.prescription_records_controller import (
    PrescriptionRecordsController,
)


class PrescriptionRecordsRoutes:
    def __init__(self):
        self.bp = Blueprint("prescription_records", __name__)
        self.controller = PrescriptionRecordsController()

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
