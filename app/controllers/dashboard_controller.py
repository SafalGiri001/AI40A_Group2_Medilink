from datetime import datetime

from flask import render_template, session

from app.controllers.base_controller import BaseController


class DashboardController(BaseController):
    def dashboard(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to view your dashboard.", "error", "auth.login"
            )

        user_name = session.get("user_name", "")
        initials = "".join(part[0] for part in user_name.split()[:2]).upper()
        now = datetime.now()
        if now.hour < 12:
            greeting = "Good morning"
        elif now.hour < 17:
            greeting = "Good afternoon"
        else:
            greeting = "Good evening"
        return render_template(
            "dashboard.html",
            user_name=user_name,
            initials=initials or "ML",
            greeting=greeting,
            today=now.strftime("%A, %B %d, %Y"),
        )
