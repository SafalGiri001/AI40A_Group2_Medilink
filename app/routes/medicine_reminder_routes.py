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
