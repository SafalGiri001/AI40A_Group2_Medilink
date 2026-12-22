from app.controllers import HealthHistoryController
from app.routes import BaseRoutes


class HealthHistoryRoutes(BaseRoutes):
    blueprint_name = "health_history"
    controller_class = HealthHistoryController

    def register(self):
        self.bp.add_url_rule(
            "/health-history",
            "index",
            self.controller.index,
        )