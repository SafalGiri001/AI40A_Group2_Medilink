from flask import Blueprint

from app.controllers.feedback_controller import FeedbackController


class FeedbackRoutes:
    def __init__(self):
        self.bp = Blueprint("feedback", __name__)
        self.controller = FeedbackController()

    def register(self):
        self.bp.add_url_rule(
            "/feedback",
            "index",
            self.controller.feedback,
            methods=["GET", "POST"],
        )
