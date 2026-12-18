from flask import Blueprint

from app.controllers.health_history_controller import HealthHistoryController


class HealthHistoryRoutes:
    def __init__(self):
        self.bp = Blueprint("health_history", __name__)
        self.controller = HealthHistoryController()

    def register(self):
        self.bp.add_url_rule(
            "/health-history",
            "index",
            self.controller.index,
        )