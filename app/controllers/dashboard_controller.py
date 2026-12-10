from datetime import datetime

from flask import render_template, session

from app.controllers.base_controller import BaseController


class DashboardController(BaseController):
    def dashboard(self):
        user_name = session.get("user_name", "")
        initials = "".join(part[0] for part in user_name.split()[:2]).upper()
        return render_template(
            "dashboard.html",
            user_name=user_name,
            initials=initials or "ML",
            today=datetime.now().strftime("%A, %B %d, %Y"),
        )
