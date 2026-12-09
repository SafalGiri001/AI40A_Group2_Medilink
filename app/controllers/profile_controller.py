from flask import render_template


class ProfileController:
    def __init__(self):
        pass

    def profile(self):
        return render_template("profilemanagement.html")

    def hospitalprofile(self):
        return render_template("hospitalprofile.html")