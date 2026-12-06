from app.controllers.emergency_controller import EmergencyController


class EmergencyRoutes:

    def __init__(self, app):
        self.app = app
        self.controller = EmergencyController()

    def register(self):
        self.app.add_url_rule(
            "/emergency-contact", "emergency_contact", self.controller.emergency_contact
        )
