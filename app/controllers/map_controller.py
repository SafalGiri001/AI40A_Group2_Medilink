from flask import render_template


class MapController:
    def __init__(self):
        pass

    def facility_map(self):
        return render_template("map.html")
