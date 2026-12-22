from app.controllers import MediBotController
from app.routes import BaseRoutes


class MediBotRoutes(BaseRoutes):
    blueprint_name = "medibot"
    controller_class = MediBotController

    def register(self):
        self.bp.add_url_rule(
            "/api/medibot/chat",
            "chat",
            self.controller.chat,
            methods=["POST"],
        )
