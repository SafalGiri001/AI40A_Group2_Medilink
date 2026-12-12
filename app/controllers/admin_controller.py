from flask import render_template
from app.controllers.base_controller import BaseController


class AdminController(BaseController):
    def __init__(self):
        pass

    def admin(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in first.", "error", "auth.login"
            )
        if self.get_current_role() != "admin":
            return self.flash_and_redirect(
                "You do not have access to that page.", "error", "dashboard.dashboard"
            )

        return render_template("adminmanagement.html")
