from flask import Blueprint
from app.controllers.auth_controller import AuthController


class AuthRoutes:

    def __init__(self):
        self.bp = Blueprint("auth", __name__)
        self.controller = AuthController()

    def register(self):
        self.bp.add_url_rule(
            "/login", "login", self.controller.login, methods=["GET", "POST"]
        )
        self.bp.add_url_rule(
            "/logout", "logout", self.controller.logout, methods=["POST"]
        )
        self.bp.add_url_rule(
            "/api/register",
            "api_register",
            self.controller.api_register,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/signup", "signup", self.controller.signup, methods=["GET", "POST"]
        )
        self.bp.add_url_rule(
            "/forgot-password", "forgot_password", self.controller.forgot_password
        )
        self.bp.add_url_rule("/mfa", "mfa", self.controller.mfa)
        self.bp.add_url_rule("/reset-code", "reset_code", self.controller.reset_code)
        self.bp.add_url_rule(
            "/reset-password", "reset_password", self.controller.reset_password
        )
        self.bp.add_url_rule(
            "/api/forgot-password",
            "api_forgot_password",
            self.controller.api_forgot_password,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/api/resend-reset-code",
            "api_resend_reset_code",
            self.controller.api_resend_reset_code,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/api/verify-reset-code",
            "api_verify_reset_code",
            self.controller.api_verify_reset_code,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/api/reset-password",
            "api_reset_password",
            self.controller.api_reset_password,
            methods=["POST"],
        )
