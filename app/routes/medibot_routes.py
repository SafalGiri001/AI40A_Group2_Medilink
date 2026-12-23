from flask import Blueprint

from app.controllers.medibot_controller import MediBotController


class MediBotRoutes:
    def __init__(self):
        self.bp = Blueprint("medibot", __name__)
        self.controller = MediBotController()

    def register(self):
        self.bp.add_url_rule(
            "/api/medibot/chat",
            "chat",
            self.controller.chat,
            methods=["POST"],
        )
