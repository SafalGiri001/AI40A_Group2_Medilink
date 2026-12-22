from flask import abort, render_template

from app.controllers import BaseController
from app.models import FirstAidModel


class PagesController(BaseController):
    def __init__(self):
        self.first_aid_model = FirstAidModel()

    def home(self):
        return render_template("homepage.html")

    def about(self):
        return render_template("about.html")

    def contact(self):
        return render_template("contact.html")

    def privacy(self):
        return render_template("privacy-policy.html")

    def terms(self):
        return render_template("terms-of-use.html")

    def first_aid(self):
        return render_template("first_aid.html")

    def first_aid_guide(self, topic):
        guide = self.first_aid_model.find_guide(topic)
        if not guide:
            abort(404)

        return render_template(
            "first_aid_guides/guide_detail.html",
            guide=guide,
        )
