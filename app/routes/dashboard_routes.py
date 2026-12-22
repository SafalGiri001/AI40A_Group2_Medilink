from app.controllers import DashboardController
from app.routes import BaseRoutes


class DashboardRoutes(BaseRoutes):
    blueprint_name = "dashboard"
    controller_class = DashboardController

    def register(self):
        self.bp.add_url_rule("/dashboard", "dashboard", self.controller.dashboard)
