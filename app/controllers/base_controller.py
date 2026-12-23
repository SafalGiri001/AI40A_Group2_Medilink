"""
BaseController is the parent class for all controllers.

Inheritance: child controllers get every helper below for free.
Encapsulation: form and session handling live in one place.
"""

import logging

from flask import flash, redirect, request, session, url_for

from app.security import enforce_active_session

auth_logger = logging.getLogger("medilink.auth")


class BaseController:
    """Parent controller with the helpers every controller needs."""

    def get_form_data(self, *fields):
        """Safely read several form fields at once, stripped of extra spaces."""
        return tuple(request.form.get(field, "").strip() for field in fields)

    def log_unauthorized_access(self, reason):
        auth_logger.warning(
            "Unauthorized access blocked reason=%s method=%s path=%s ip=%s user_id=%s",
            reason,
            request.method,
            request.path,
            request.remote_addr,
            session.get("user_id"),
        )

    def is_logged_in(self):
        """Check if a user is currently logged in with a live session."""
        if "user_id" not in session:
            self.log_unauthorized_access("not_signed_in")
            return False
        if not enforce_active_session():
            self.log_unauthorized_access("session_expired")
            return False
        return True

    def get_current_user_id(self):
        """Get the logged-in user's ID from session."""
        return session.get("user_id")

    def get_current_role(self):
        """Get the logged-in user's role from session."""
        return session.get("role")

    def parse_review_payload(self):
        """Validate the shared rating/comment JSON used by doctor and hospital reviews."""
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return None, None, "Please choose a rating from 1 to 5 stars."

        raw_rating = data.get("rating")
        if isinstance(raw_rating, bool):
            return None, None, "Please choose a rating from 1 to 5 stars."
        if isinstance(raw_rating, float):
            if not raw_rating.is_integer():
                return None, None, "Please choose a rating from 1 to 5 stars."
            raw_rating = int(raw_rating)
        try:
            rating = int(raw_rating)
        except (TypeError, ValueError):
            return None, None, "Please choose a rating from 1 to 5 stars."

        if not 1 <= rating <= 5:
            return None, None, "Please choose a rating from 1 to 5 stars."

        raw_comment = data.get("comment")
        if not isinstance(raw_comment, str):
            return None, None, "Please write a few words about your experience."
        comment = raw_comment.strip()
        if len(comment) < 3:
            return None, None, "Please write a few words about your experience."
        if len(comment) > 1000:
            return None, None, "Review is too long (1000 characters max)."

        return rating, comment, None

    def flash_and_redirect(self, message, category, endpoint):
        """Show a flash message and redirect to a page."""
        flash(message, category)
        return redirect(url_for(endpoint))
