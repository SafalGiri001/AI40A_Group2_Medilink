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
            "/verify-email",
            "verify_email",
            self.controller.verify_email,
            methods=["GET", "POST"],
        )
        self.bp.add_url_rule(
            "/verify-email/resend",
            "resend_verification",
            self.controller.resend_verification,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/forgot-password",
            "forgot_password",
            self.controller.forgot_password,
            methods=["GET", "POST"],
        )
        self.bp.add_url_rule("/mfa", "mfa", self.controller.mfa)
        self.bp.add_url_rule(
            "/reset-code",
            "reset_code",
            self.controller.reset_code,
            methods=["GET", "POST"],
        )
        self.bp.add_url_rule(
            "/reset-code/resend",
            "resend_reset_code",
            self.controller.resend_reset_code,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/reset-password",
            "reset_password",
            self.controller.reset_password,
            methods=["GET", "POST"],
        )
