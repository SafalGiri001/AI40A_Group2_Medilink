from app.controllers import ProfileController
from app.routes import BaseRoutes


class ProfileRoutes(BaseRoutes):
    blueprint_name = "profile"
    controller_class = ProfileController

    def register(self):
        self.bp.add_url_rule(
            "/profile",
            "profile",
            self.controller.profile,
            methods=["GET", "POST"],
        )
        self.bp.add_url_rule(
            "/profile/password",
            "change_password",
            self.controller.change_password,
            methods=["POST"],
        )

