from flask import abort, flash, redirect, render_template, request, session, url_for

import config
from app.controllers.base_controller import BaseController
from app.extensions import limiter
from app.models.feedback_model import FeedbackModel
from app.models.first_aid_model import FirstAidModel


class PagesController(BaseController):
    def __init__(self):
        self.first_aid_model = FirstAidModel()

    def home(self):
        return render_template("homepage.html")

    def about(self):
        return render_template("about.html")

    @limiter.limit(config.FEEDBACK_RATE_LIMIT, methods=["POST"])
    def submit_feedback(self):
        name = request.form.get("name", "").strip() or session.get("user_name", "")
        email = request.form.get("email", "").strip() or session.get("user_email", "")
        _, error = FeedbackModel().create(
            session.get("user_id"),
            name,
            email,
            request.form.get("category", "General"),
            request.form.get("subject", ""),
            request.form.get("message", ""),
        )
        if error:
            flash(error, "error")
        else:
            flash("Thank you! Your feedback has been sent to the MediLink team.", "success")
        return redirect(url_for("pages.about") + "#contact")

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