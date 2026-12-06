from flask import render_template


class MapController:

    def facility_map(self):
        return render_template("map.html")
