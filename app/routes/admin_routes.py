from app.controllers.admin_controller import AdminController


class AdminRoutes:

    def __init__(self, app):
        self.app = app
        self.controller = AdminController()

    def register(self):
        self.app.add_url_rule("/admin", "admin", self.controller.admin)
