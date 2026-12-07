from flask import render_template


class AdminController:
    def __init__(self):
        pass

    def admin(self):
        return render_template("Admin Management Portal/index.html")
