from flask import render_template, request

from app.controllers.base_controller import BaseController
from app.models.health_history_model import HealthHistoryModel, RECORD_TYPES


class HealthHistoryController(BaseController):
    def __init__(self):
        self.health_history_model = HealthHistoryModel()

    def index(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to view your health history.",
                "error",
                "auth.login",
            )

        query = str(request.args.get("q", "")).strip()[:100]
        record_type = str(request.args.get("type", "")).strip().lower()
        if record_type not in RECORD_TYPES:
            record_type = ""

        records = self.health_history_model.for_user(
            self.get_current_user_id(),
            query=query,
            record_type=record_type,
        )

        return render_template(
            "health-history.html",
            records=records,
            query=query,
            selected_type=record_type,
            record_types=RECORD_TYPES,
        )