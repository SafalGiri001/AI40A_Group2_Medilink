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
        return render_template("adminmanagement.html")
