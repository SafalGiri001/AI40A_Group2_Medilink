from flask import render_template

from app.controllers.base_controller import BaseController


class CalendarController(BaseController):
    def index(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to view your calendar.", "error", "auth.login"
            )
        return render_template("calendar.html")
