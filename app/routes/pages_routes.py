from flask import Blueprint
from app.controllers.pages_controller import PagesController


class PagesRoutes:
    def __init__(self):
        self.bp = Blueprint("pages", __name__)
        self.controller = PagesController()

    def register(self):
        self.bp.add_url_rule("/", "home", self.controller.home)
        self.bp.add_url_rule("/home", "home_page", self.controller.home)
        self.bp.add_url_rule("/homepage", "homepage", self.controller.home)
        self.bp.add_url_rule("/about", "about", self.controller.about)
        self.bp.add_url_rule(
            "/feedback",
            "submit_feedback",
            self.controller.submit_feedback,
            methods=["POST"],
        )
        self.bp.add_url_rule("/contact", "contact", self.controller.contact)
        self.bp.add_url_rule("/privacy-policy", "privacy", self.controller.privacy)
        self.bp.add_url_rule("/terms-of-use", "terms", self.controller.terms)

        # First Aid Main Page
        self.bp.add_url_rule(
            "/first-aid",
            "first_aid",
            self.controller.first_aid
        )

        # Individual First Aid Guide Pages
        self.bp.add_url_rule(
            "/first-aid/<topic>",
            "first_aid_guide",
            self.controller.first_aid_guide
        )

        return self.bp