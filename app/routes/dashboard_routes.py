from app.controllers.dashboard_controller import DashboardController


class DashboardRoutes:

    def __init__(self, app):
        self.app = app
        self.controller = DashboardController()

    def register(self):
        self.app.add_url_rule("/dashboard", "dashboard", self.controller.dashboard)
