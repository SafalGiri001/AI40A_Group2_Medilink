from app.controllers.auth_controller import AuthController


class AuthRoutes:

    def __init__(self, app):
        self.app = app
        self.controller = AuthController()

    def register(self):
        self.app.add_url_rule("/login", "login", self.controller.login)
        self.app.add_url_rule("/signup", "signup", self.controller.signup)
        self.app.add_url_rule(
            "/forgot-password", "forgot_password", self.controller.forgot_password
        )
        self.app.add_url_rule("/mfa", "mfa", self.controller.mfa)
        self.app.add_url_rule("/reset-code", "reset_code", self.controller.reset_code)
        self.app.add_url_rule(
            "/reset-password", "reset_password", self.controller.reset_password
        )
