from flask import Blueprint

from app.controllers.calendar_controller import CalendarController


class CalendarRoutes:
    def __init__(self):
        self.bp = Blueprint("calendar", __name__)
        self.controller = CalendarController()

    def register(self):
        self.bp.add_url_rule("/calendar", "index", self.controller.index)
        self.bp.add_url_rule(
            "/api/calendar/events",
            "list_events",
            self.controller.list_events,
            methods=["GET"],
        )
        self.bp.add_url_rule(
            "/api/calendar/events",
            "create_event",
            self.controller.create_event,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/api/calendar/events/<int:event_id>",
            "update_event",
            self.controller.update_event,
            methods=["PUT", "PATCH"],
        )
        self.bp.add_url_rule(
            "/api/calendar/events/<int:event_id>",
            "delete_event",
            self.controller.delete_event,
            methods=["DELETE"],
        )
        self.bp.add_url_rule(
            "/api/calendar/reminders/active",
            "list_active_reminders",
            self.controller.list_active_reminders,
            methods=["GET"],
        )
        self.bp.add_url_rule(
            "/api/calendar/reminders/<int:event_id>/snooze",
            "snooze_reminder",
            self.controller.snooze_reminder,
            methods=["POST", "PATCH"],
        )
        self.bp.add_url_rule(
            "/api/calendar/reminders/<int:event_id>/dismiss",
            "dismiss_reminder",
            self.controller.dismiss_reminder,
            methods=["POST", "PATCH"],
        )
