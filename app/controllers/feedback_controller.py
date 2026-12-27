from flask import flash, redirect, render_template, request, url_for

import config
from app.controllers.base_controller import BaseController
from app.extensions import limiter
from app.models.feedback_model import FEEDBACK_TYPES, STATUS_LABELS, FeedbackModel


class FeedbackController(BaseController):
    def __init__(self):
        self.feedback_model = FeedbackModel()
        self.type_labels = {key: label for key, label, _ in FEEDBACK_TYPES}

    @staticmethod
    def _validate(feedback_type, message):
        errors = []
        allowed_types = {key for key, _, _ in FEEDBACK_TYPES}
        if feedback_type not in allowed_types:
            errors.append("Please select a feedback type.")
        if not message:
            errors.append("Please enter your feedback.")
        elif len(message) < 5:
            errors.append("Please write at least 5 characters of feedback.")
        elif len(message) > 2000:
            errors.append("Feedback must be 2000 characters or fewer.")
        return errors

    def _recent(self, user_id):
        rows = self.feedback_model.recent_for_user(user_id)
        for row in rows:
            row["type_label"] = self.type_labels.get(
                row.get("feedback_type"), "Feedback"
            )
            row["status_label"] = STATUS_LABELS.get(row.get("status"), "Received")
        return rows

    def _render(self, selected_type="", message="", status=200):
        return (
            render_template(
                "feedback.html",
                feedback_types=FEEDBACK_TYPES,
                selected_type=selected_type,
                message=message,
                recent_feedback=self._recent(self.get_current_user_id()),
            ),
            status,
        )

    @limiter.limit(config.FEEDBACK_RATE_LIMIT, methods=["POST"])
    def feedback(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to send feedback.",
                "error",
                "auth.login",
            )

        user_id = self.get_current_user_id()
        if request.method == "POST":
            feedback_type = request.form.get("feedback_type", "").strip().lower()
            message = request.form.get("message", "").strip()

            errors = self._validate(feedback_type, message)
            if errors:
                for error in errors:
                    flash(error, "error")
                return self._render(feedback_type, message, status=400)

            self.feedback_model.create(user_id, feedback_type, message)
            flash(
                "Thank you! Your feedback has been submitted successfully.",
                "success",
            )
            return redirect(url_for("feedback.index"))

        return self._render()
