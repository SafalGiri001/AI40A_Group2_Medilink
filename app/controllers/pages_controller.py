from flask import render_template


class PagesController:
    def __init__(self):
        pass

    def home(self):
        return render_template("homepage.html")

    def about(self):
        return render_template("about.html")

    def privacy(self):
        return render_template("privacy-policy.html")

    def terms(self):
        return render_template("terms-of-use.html")

    def first_aid(self):
        return render_template("first_aid.html")