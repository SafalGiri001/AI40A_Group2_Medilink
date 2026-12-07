from flask import Blueprint
from app.controllers.dashboard_controller import DashboardController


class DashboardRoutes:

    def __init__(self):
        self.bp = Blueprint("dashboard", __name__)
        self.controller = DashboardController()

    def register(self):
        self.bp.add_url_rule("/dashboard", "dashboard", self.controller.dashboard)
