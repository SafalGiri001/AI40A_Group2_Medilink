from flask import Blueprint

from app.controllers.calendar_controller import CalendarController


class CalendarRoutes:
    def __init__(self):
        self.bp = Blueprint("calendar", __name__)
        self.controller = CalendarController()

    def register(self):
        self.bp.add_url_rule("/calendar", "index", self.controller.index)
