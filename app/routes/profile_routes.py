from app.controllers.profile_controller import ProfileController


class ProfileRoutes:

    def __init__(self, app):
        self.app = app
        self.controller = ProfileController()

    def register(self):
        self.app.add_url_rule("/profile", "profile", self.controller.profile)
        self.app.add_url_rule("/index", "profile", self.controller.profile)
