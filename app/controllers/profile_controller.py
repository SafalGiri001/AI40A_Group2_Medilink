from flask import render_template


class ProfileController:

    def profile(self):
        return render_template("profile management/index.html")
