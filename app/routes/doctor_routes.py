from flask import Blueprint

from app.controllers.doctor_controller import DoctorController


class DoctorRoutes:

    def __init__(self):
        self.bp = Blueprint("doctors", __name__)
        self.controller = DoctorController()

    def register(self):
        self.bp.add_url_rule("/doctors", "search", self.controller.search)
        self.bp.add_url_rule(
            "/find-hospital", "find_hospital", self.controller.find_hospital
        )
        self.bp.add_url_rule(
            "/doctors/<int:doctor_id>", "doctor_detail", self.controller.doctor_detail
        )
        self.bp.add_url_rule(
            "/api/doctors/search", "api_search", self.controller.api_search
        )
        self.bp.add_url_rule(
            "/api/doctors/<int:doctor_id>", "api_doctor", self.controller.api_doctor
        )
        self.bp.add_url_rule(
            "/api/doctors/<int:doctor_id>/reviews",
            "create_review",
            self.controller.create_review,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/api/appointments",
            "list_appointments",
            self.controller.list_appointments,
            methods=["GET"],
        )
        self.bp.add_url_rule(
            "/api/appointments",
            "create_appointment",
            self.controller.create_appointment,
            methods=["POST"],
        )
