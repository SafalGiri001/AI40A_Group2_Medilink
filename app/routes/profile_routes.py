from flask import Blueprint
from app.controllers.profile_controller import ProfileController


class ProfileRoutes:

    def __init__(self):
        self.bp = Blueprint("profile", __name__)
        self.controller = ProfileController()

    def register(self):
        self.bp.add_url_rule(
            "/profile",
            "profile",
            self.controller.profile,
            methods=["GET", "POST"],
        )
        self.bp.add_url_rule(
            "/profile/mfa",
            "update_mfa",
            self.controller.update_mfa,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/profile/photo",
            "profile_photo",
            self.controller.profile_photo,
            methods=["GET"],
        )
        self.bp.add_url_rule(
            "/profile/password",
            "change_password",
            self.controller.change_password,
            methods=["POST"],
        )

