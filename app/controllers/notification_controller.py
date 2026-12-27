import json
import time

from flask import Response, current_app, jsonify, request, stream_with_context

import config
from app.controllers.base_controller import BaseController
from app.models.notification_model import (
    NOTIFICATION_CATEGORIES,
    NotificationModel,
)


class NotificationController(BaseController):
    def __init__(self):
        self.notification_model = NotificationModel()

    def _payload(self, user_id):
        items = [
            self.notification_model.serialize(row)
            for row in self.notification_model.list_for_user(user_id)
        ]
        counts = {
            category: sum(
                1
                for item in items
                if item["category"] == category and not item["is_read"]
            )
            for category in NOTIFICATION_CATEGORIES
        }
        return {
            "notifications": items,
            "unread": sum(1 for item in items if not item["is_read"]),
            "counts": counts,
        }

    def _request_value(self, key):
        body = request.get_json(silent=True) or {}
        value = request.form.get(key)
        if value is None:
            value = body.get(key)
        if value is None:
            return ""
        return str(value)

    def _safe_link(self, value):
        link = str(value or "").strip()
        if link.startswith("/") and not link.startswith("//"):
            return link[:255]
        return ""

    def list_notifications(self):
        if not self.is_logged_in():
            return jsonify({"error": "Please log in."}), 401

        user_id = self.get_current_user_id()
        self.notification_model.seed_demo_if_empty(user_id)
        payload = self._payload(user_id)

        category = request.args.get("category", "").strip().lower()
        if category in NOTIFICATION_CATEGORIES:
            payload["notifications"] = [
                item
                for item in payload["notifications"]
                if item["category"] == category
            ]
        return jsonify(payload)

    def mark_read(self, notification_id):
        if not self.is_logged_in():
            return jsonify({"error": "Please log in."}), 401

        user_id = self.get_current_user_id()
        self.notification_model.mark_read(notification_id, user_id)
        return jsonify(self._payload(user_id))

    def mark_all_read(self):
        if not self.is_logged_in():
            return jsonify({"error": "Please log in."}), 401

        user_id = self.get_current_user_id()
        self.notification_model.mark_all_read(user_id)
        return jsonify(self._payload(user_id))

    def clear_notification(self, notification_id):
        if not self.is_logged_in():
            return jsonify({"error": "Please log in."}), 401

        user_id = self.get_current_user_id()
        self.notification_model.clear(notification_id, user_id)
        return jsonify(self._payload(user_id))

    def clear_all(self):
        if not self.is_logged_in():
            return jsonify({"error": "Please log in."}), 401

        user_id = self.get_current_user_id()
        self.notification_model.clear_all(user_id)
        return jsonify(self._payload(user_id))

    def create_notification(self):
        if not self.is_logged_in():
            return jsonify({"error": "Please log in."}), 401

        if not (
            current_app.debug or current_app.testing or config.FLASK_DEBUG
        ):
            return jsonify({"error": "Not found."}), 404

        user_id = self.get_current_user_id()
        category = (self._request_value("category") or "direct").strip().lower()
        if category not in NOTIFICATION_CATEGORIES:
            category = "direct"
        status = (self._request_value("status") or "In progress").strip()
        message = (
            self._request_value("message")
            or "New MediLink update: your dashboard has fresh activity."
        ).strip()
        group_code = (self._request_value("group_code") or "ML-01").strip()
        raw_link = self._request_value("link").strip()
        link = self._safe_link(raw_link) if raw_link else "/dashboard"

        self.notification_model.create(
            user_id,
            group_code=group_code,
            category=category,
            status=status,
            message=message,
            link=link,
        )
        return jsonify(self._payload(user_id)), 201

    def _fresh_payload(self, user_id):
        # A new app context gets its own DB connection, so the stream sees
        # rows committed after the connection first opened.
        with current_app.app_context():
            return self._payload(user_id)

    def stream(self):
        if not self.is_logged_in():
            return jsonify({"error": "Please log in."}), 401

        user_id = self.get_current_user_id()
        self.notification_model.seed_demo_if_empty(user_id)

        def event_stream():
            last_payload = None
            while True:
                try:
                    payload = self._fresh_payload(user_id)
                    encoded = json.dumps(payload, separators=(",", ":"))
                except Exception:
                    yield ": notification stream retrying\n\n"
                    time.sleep(2)
                    continue

                if encoded != last_payload:
                    last_payload = encoded
                    yield f"event: notifications\ndata: {encoded}\n\n"
                else:
                    yield ": keep-alive\n\n"
                time.sleep(1.2)

        response = Response(
            stream_with_context(event_stream()),
            mimetype="text/event-stream",
        )
        response.headers["Cache-Control"] = "no-cache, no-transform"
        response.headers["X-Accel-Buffering"] = "no"
        response.headers["Connection"] = "keep-alive"
        return response
