from flask import Blueprint

from app.controllers.medicine_reminder_controller import MedicineReminderController


class MedicineReminderRoutes:
    def __init__(self):
        self.bp = Blueprint("medicine_reminder", __name__)
        self.controller = MedicineReminderController()

    def register(self):
        self.bp.add_url_rule(
            "/medicine-reminder", "index", self.controller.index
        )
        self.bp.add_url_rule(
            "/api/medicine-reminders",
            "api_list",
            self.controller.api_list,
            methods=["GET"],
        )
        self.bp.add_url_rule(
            "/api/medicine-reminders",
            "api_create",
            self.controller.api_create,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/api/medicine-reminders/reset",
            "api_reset",
            self.controller.api_reset,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/api/medicine-reminders/<int:reminder_id>/status",
            "api_status",
            self.controller.api_status,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/api/medicine-reminders/<int:reminder_id>",
            "api_delete",
            self.controller.api_delete,
            methods=["DELETE"],
        )
