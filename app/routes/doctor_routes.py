from flask import Blueprint

from app.controllers.doctor_controller import DoctorController


class DoctorRoutes:

    def __init__(self):
        self.bp = Blueprint("doctors", __name__)
        self.controller = DoctorController()

    def register(self):
        self.bp.add_url_rule("/find-hospital", "find_hospital", self.controller.doctor_profile)
        self.bp.add_url_rule("/doctors", "doctor_list", self.controller.doctor_profile)
        self.bp.add_url_rule("/doctors/<int:doctor_id>", "doctor_detail", self.controller.doctor_profile)
        self.bp.add_url_rule("/api/doctors/search", "search_doctors", self.controller.search_doctors)
        self.bp.add_url_rule("/api/doctors/<int:doctor_id>", "get_doctor_api", self.controller.get_doctor_api)
        self.bp.add_url_rule(
            "/api/appointments",
            "book_appointment",
            self.controller.book_appointment,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/api/appointments",
            "list_appointments",
            self.controller.get_appointments_api,
            methods=["GET"],
        )
