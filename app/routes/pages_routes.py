from app.controllers.pages_controller import PagesController


class PagesRoutes:

    def __init__(self, app):
        self.app = app
        self.controller = PagesController()

    def register(self):
        self.app.add_url_rule("/", "home", self.controller.home)
        self.app.add_url_rule("/home", "home", self.controller.home)
        self.app.add_url_rule("/homepage", "home", self.controller.home)
        self.app.add_url_rule("/about", "about", self.controller.about)
        self.app.add_url_rule("/privacy-policy", "privacy", self.controller.privacy)
        self.app.add_url_rule("/terms-of-use", "terms", self.controller.terms)
