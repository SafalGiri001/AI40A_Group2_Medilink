from flask import Blueprint

from app.controllers.doctor_controller import DoctorController


class DoctorRoutes:

    def __init__(self):
        self.bp = Blueprint("doctors", __name__)
        self.controller = DoctorController()

    def register(self):
        self.bp.add_url_rule("/doctors", "search", self.controller.search)
