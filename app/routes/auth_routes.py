from flask import Blueprint
from app.controllers.auth_controller import AuthController


class AuthRoutes:

    def __init__(self):
        self.bp = Blueprint("auth", __name__)
        self.controller = AuthController()
        self.register()

    def register(self):

        self.bp.add_url_rule(
            "/signup", "signup", self.controller.signup, methods=["GET", "POST"]
        )
        
        self.bp.add_url_rule(
            "/login", "login", self.controller.login, methods=["GET", "POST"]
        )
        self.bp.add_url_rule(
            "/api/register",
            "api_register",
            self.controller.api_register,
            methods=["POST"],
        )



        self.bp.add_url_rule("/login", "login", self.controller.login)
        self.bp.add_url_rule("/signup", "signup", self.controller.signup)
        self.bp.add_url_rule(
            "/forgot-password", "forgot_password", self.controller.forgot_password
        )
        self.bp.add_url_rule("/mfa", "mfa", self.controller.mfa)
        self.bp.add_url_rule("/reset-code", "reset_code", self.controller.reset_code)
        self.bp.add_url_rule(
            "/reset-password", "reset_password", self.controller.reset_password
        )
