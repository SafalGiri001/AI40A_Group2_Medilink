from flask import render_template

from app.controllers.base_controller import BaseController


class MapController(BaseController):
    def facility_map(self):
        return render_template("map.html")
