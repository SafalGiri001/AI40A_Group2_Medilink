"""
BaseController is the parent class for all controllers.

Inheritance: child controllers get every helper below for free.
Encapsulation: form and session handling live in one place.
"""

from flask import flash, redirect, request, session, url_for


class BaseController:
    """Parent controller with the helpers every controller needs."""

    def get_form_data(self, *fields):
        """Safely read several form fields at once, stripped of extra spaces."""
        return tuple(request.form.get(field, "").strip() for field in fields)

    def is_logged_in(self):
        """Check if a user is currently logged in."""
        return "user_id" in session

    def get_current_user_id(self):
        """Get the logged-in user's ID from session."""
        return session.get("user_id")

    def get_current_role(self):
        """Get the logged-in user's role from session."""
        return session.get("role")

    def flash_and_redirect(self, message, category, endpoint):
        """Show a flash message and redirect to a page."""
        flash(message, category)
        return redirect(url_for(endpoint))
