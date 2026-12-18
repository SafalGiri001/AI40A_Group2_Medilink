from flask import Blueprint
from app.controllers.admin_controller import AdminController


class AdminRoutes:

    def __init__(self):
        self.bp = Blueprint("admin", __name__)
        self.controller = AdminController()

    def register(self):
        self.bp.add_url_rule("/admin", "admin", self.controller.admin)
        self.bp.add_url_rule("/admin/users", "users", self.controller.users)
        self.bp.add_url_rule("/admin/hospitals", "hospitals", self.controller.hospitals)
        self.bp.add_url_rule(
            "/admin/emergency", "emergency", self.controller.emergency
        )
