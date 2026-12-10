from flask import Blueprint
from app.controllers.profile_controller import ProfileController


class ProfileRoutes:

    def __init__(self):
        self.bp = Blueprint("profile", __name__)
        self.controller = ProfileController()

    def register(self):
        self.bp.add_url_rule(
            "/profilemanagement", "profile", self.controller.profile
        )
        self.bp.add_url_rule(
            "/profile", "profile_alias", self.controller.profile
        )

