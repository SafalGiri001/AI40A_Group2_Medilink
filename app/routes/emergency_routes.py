from flask import Blueprint
from app.controllers.emergency_controller import EmergencyController


class EmergencyRoutes:

    def __init__(self):
        self.bp = Blueprint("emergency", __name__)
        self.controller = EmergencyController()

    def register(self):
        self.bp.add_url_rule(
            "/emergency-contact", "emergency_contact", self.controller.emergency_contact
        )
        self.bp.add_url_rule(
            "/emergency-support", "emergency_support", self.controller.emergency_support
        )
        self.bp.add_url_rule(
            "/emergencyfinder", "emergency_finder", self.controller.emergency_finder
        )
        self.bp.add_url_rule(
            "/trauma-centers", "trauma_centers", self.controller.trauma_centers
        )
        self.bp.add_url_rule(
            "/api/emergency-contacts",
            "api_contacts",
            self.controller.api_contacts,
        )
