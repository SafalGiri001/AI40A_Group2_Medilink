from app.controllers import AdminController
from app.routes import BaseRoutes


class AdminRoutes(BaseRoutes):
    blueprint_name = "admin"
    controller_class = AdminController

    def register(self):
        self.bp.add_url_rule("/admin", "admin", self.controller.admin)
        self.bp.add_url_rule("/admin/users", "users", self.controller.users)
        self.bp.add_url_rule("/admin/hospitals", "hospitals", self.controller.hospitals)
        self.bp.add_url_rule(
            "/admin/emergency", "emergency", self.controller.emergency
        )
