from flask import render_template


class DashboardController:
    def __init__(self):
        pass

    def dashboard(self):
        return render_template("dashboard.html")
