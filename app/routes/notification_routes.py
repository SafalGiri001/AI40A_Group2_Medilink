from flask import Blueprint

from app.controllers.notification_controller import NotificationController


class NotificationRoutes:
    def __init__(self):
        self.bp = Blueprint(
            "notifications",
            __name__,
            url_prefix="/api/notifications",
        )
        self.controller = NotificationController()

    def register(self):
        self.bp.add_url_rule(
            "",
            "list_notifications",
            self.controller.list_notifications,
            methods=["GET"],
        )
        self.bp.add_url_rule(
            "/stream",
            "stream",
            self.controller.stream,
            methods=["GET"],
        )
        self.bp.add_url_rule(
            "/read-all",
            "mark_all_read",
            self.controller.mark_all_read,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/clear-all",
            "clear_all",
            self.controller.clear_all,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/<int:notification_id>/read",
            "mark_read",
            self.controller.mark_read,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/<int:notification_id>/clear",
            "clear_notification",
            self.controller.clear_notification,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/test",
            "create_notification",
            self.controller.create_notification,
            methods=["POST"],
        )
