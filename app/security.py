"""Session activity tracking and timeout enforcement."""

import time

from flask import (
    current_app,
    flash,
    has_app_context,
    jsonify,
    redirect,
    request,
    session,
    url_for,
)

import config

SESSION_LAST_ACTIVITY_KEY = "last_activity"


def session_timeout_seconds():
    minutes = config.SESSION_TIMEOUT_MINUTES
    if has_app_context():
        minutes = current_app.config.get("SESSION_TIMEOUT_MINUTES", minutes)
    return max(1, int(minutes)) * 60


def mark_session_active(now=None):
    session[SESSION_LAST_ACTIVITY_KEY] = int(time.time() if now is None else now)


def session_has_timed_out(now=None):
    last_activity = session.get(SESSION_LAST_ACTIVITY_KEY)
    if last_activity is None:
        return False
    try:
        last_activity = float(last_activity)
    except (TypeError, ValueError):
        return True
    current = time.time() if now is None else now
    return current - last_activity > session_timeout_seconds()


def enforce_active_session(touch=True):
    """Keep a live signed-in session active, or clear it once it has expired."""
    if "user_id" not in session:
        return True
    if session_has_timed_out():
        session.clear()
        return False
    if touch:
        mark_session_active()
    return True


def _wants_json():
    return (
        request.path.startswith("/api/")
        or request.accept_mimetypes.best == "application/json"
    )


def expire_inactive_session():
    """Before-request hook that ends idle sessions on the server."""
    if "user_id" not in session:
        return None

    if request.endpoint == "static":
        if session_has_timed_out():
            session.clear()
        return None

    if session_has_timed_out():
        import logging

        logging.getLogger("medilink.auth").warning(
            "Unauthorized access blocked reason=session_expired path=%s ip=%s user_id=%s",
            request.path,
            request.remote_addr,
            session.get("user_id"),
        )
        session.clear()
        if _wants_json():
            return jsonify(
                {"error": "Your session expired after inactivity. Please log in again."}
            ), 401
        flash("You were logged out after inactivity. Please log in again.", "error")
        return redirect(url_for("auth.login"))

    mark_session_active()
    return None


def register_session_timeout(app):
    app.before_request(expire_inactive_session)
