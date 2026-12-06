from app.controllers.map_controller import MapController


class MapRoutes:

    def __init__(self, app):
        self.app = app
        self.controller = MapController()

    def register(self):
        self.app.add_url_rule("/map", "facility_map", self.controller.facility_map)
