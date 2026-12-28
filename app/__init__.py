from datetime import datetime, timedelta
import logging
from logging.handlers import RotatingFileHandler
import os
import secrets

import click
from flask import Flask, current_app, g, jsonify, render_template, request, session
from flask_wtf.csrf import CSRFError
from pymysql.err import OperationalError, ProgrammingError

import config
from app.extensions import csrf, limiter
from app.models.database import close_request_connection
from app.security import register_session_timeout, session_timeout_seconds


def csp_nonce():
    nonce = getattr(g, "csp_nonce", None)
    if not nonce:
        nonce = secrets.token_urlsafe(16)
        g.csp_nonce = nonce
    return nonce


def content_security_policy(nonce):
    return (
        "default-src 'self'; "
        f"script-src 'self' 'nonce-{nonce}' https://unpkg.com; "
        "style-src 'self' https://unpkg.com https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com data:; "
        "img-src 'self' data: https://*.tile.openstreetmap.org https://unpkg.com; "
        "connect-src 'self' https://router.project-osrm.org "
        "https://*.tile.openstreetmap.org; "
        "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
    )


SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(self)",
}

SENSITIVE_PATH_PREFIXES = (
    "/api/",
    "/dashboard",
    "/profile",
    "/vault",
    "/prescriptions",
    "/prescription-checker",
    "/emergency-qr",
    "/health-history",
    "/admin",
)


def add_security_headers(response):
    headers = {
        **SECURITY_HEADERS,
        "Content-Security-Policy": content_security_policy(csp_nonce()),
    }
    for header, value in headers.items():
        response.headers.setdefault(header, value)
    path = request.path or ""
    is_static = path.startswith("/static/")
    if is_static and request.args.get("v") and response.status_code == 200:
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    is_sensitive = session.get("user_id") is not None or path.startswith(
        SENSITIVE_PATH_PREFIXES
    )
    if not is_static and is_sensitive and "Cache-Control" not in response.headers:
        response.headers["Cache-Control"] = "no-store"
    return response


AUTH_LOGGER_NAME = "medilink.auth"
EMERGENCY_LOGGER_NAME = "medilink.emergency_qr"
for _logger_name in (EMERGENCY_LOGGER_NAME, AUTH_LOGGER_NAME):
    _logger = logging.getLogger(_logger_name)
    if not any(isinstance(handler, logging.NullHandler) for handler in _logger.handlers):
        _logger.addHandler(logging.NullHandler())


def _request_is_api():
    return (
        request.path.startswith("/api/")
        or request.accept_mimetypes.best == "application/json"
    )


NOTIFICATION_EVENTS = {
    ("profile.profile", "POST"): {
        "group_code": "PROFILE-03",
        "category": "watching",
        "status": "Completed",
        "message": "Your profile details were updated.",
        "link": "/profile",
    },
    ("vault.upload_record", "POST"): {
        "group_code": "VAULT-02",
        "category": "direct",
        "status": "Completed",
        "message": "A new record was added to your health vault.",
        "link": "/vault",
    },
    ("vault.update_record", "POST"): {
        "group_code": "VAULT-02",
        "category": "direct",
        "status": "Completed",
        "message": "A health vault record was updated.",
        "link": "/vault",
    },
    ("vault.delete_record", "POST"): {
        "group_code": "VAULT-02",
        "category": "direct",
        "status": "Completed",
        "message": "A health vault record was removed.",
        "link": "/vault",
    },
    ("vault.create_share_link", "POST"): {
        "group_code": "VAULT-02",
        "category": "watching",
        "status": "In progress",
        "message": "A new health record share link was created.",
        "link": "/vault",
    },
    ("vault.revoke_share_link", "POST"): {
        "group_code": "VAULT-02",
        "category": "watching",
        "status": "Completed",
        "message": "A health record share link was revoked.",
        "link": "/vault",
    },
    ("prescription_records.upload", "POST"): {
        "group_code": "RX-01",
        "category": "direct",
        "status": "Completed",
        "message": "A prescription was saved to your records.",
        "link": "/prescriptions",
    },
    ("prescription_records.edit", "POST"): {
        "group_code": "RX-01",
        "category": "direct",
        "status": "Completed",
        "message": "A prescription record was updated.",
        "link": "/prescriptions",
    },
    ("prescription_records.delete", "POST"): {
        "group_code": "RX-01",
        "category": "direct",
        "status": "Completed",
        "message": "A prescription record was deleted.",
        "link": "/prescriptions",
    },
}


def create_action_notification(response):
    if request.method != "POST" or response.status_code >= 400:
        return response

    user_id = session.get("user_id")
    event = NOTIFICATION_EVENTS.get((request.endpoint or "", request.method))
    if not user_id or not event:
        return response

    try:
        from app.models.notification_model import NotificationModel

        NotificationModel().create(user_id, **event)
    except Exception:
        current_app.logger.exception("Could not save action notification.")
    return response


def _wants_json():
    if request.path.startswith("/api/"):
        return True
    best = request.accept_mimetypes.best
    if best == "application/json":
        return request.accept_mimetypes[best] > request.accept_mimetypes["text/html"]
    return False


def _json_error(status, code, message):
    return jsonify({"errors": {code: message}}), status


def too_many_requests(error):
    """Keep the login page for browser form posts, return JSON for API clients."""
    logging.getLogger(AUTH_LOGGER_NAME).warning(
        "Blocked request reason=rate_limit method=%s path=%s ip=%s",
        request.method,
        request.path,
        request.remote_addr,
    )
    if _wants_json():
        return _json_error(
            429,
            "rate_limit",
            "Too many requests. Please wait a minute and try again.",
        )
    return render_template(
        "login-page.html",
        error="Too many login attempts. Please wait a minute and try again.",
    ), 429


def configure_logging(app):
    level_name = str(app.config.get("LOG_LEVEL", "INFO")).upper()
    level = getattr(logging, level_name, logging.INFO)
    configured = []
    log_file = app.config.get("LOG_FILE")
    log_path = os.path.abspath(log_file) if log_file else None
    if log_path:
        os.makedirs(os.path.dirname(log_path), exist_ok=True)

    for name in (EMERGENCY_LOGGER_NAME, AUTH_LOGGER_NAME):
        logger = logging.getLogger(name)
        logger.setLevel(level)
        if log_path:
            already_configured = any(
                isinstance(handler, RotatingFileHandler)
                and getattr(handler, "baseFilename", None) == log_path
                for handler in logger.handlers
            )
            if not already_configured:
                handler = RotatingFileHandler(
                    log_path, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
                )
                handler.setLevel(level)
                handler.setFormatter(
                    logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
                )
                logger.addHandler(handler)
        configured.append(logger)
    return configured[0]


def add_static_version(endpoint, values):
    """Put the file's modified time in static URLs so browsers can cache them."""
    if endpoint == "static" and "filename" in values:
        file_path = os.path.join(current_app.static_folder, values["filename"])
        if os.path.isfile(file_path):
            values["v"] = int(os.path.getmtime(file_path))


def create_app():
    if not config.SECRET_KEY:
        raise RuntimeError(
            "SECRET_KEY is not set. Copy .env.example to .env and set a secret value."
        )
    app = Flask(__name__)
    app.secret_key = config.SECRET_KEY
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(
        days=config.REMEMBER_SESSION_DAYS
    )
    app.config["SESSION_REFRESH_EACH_REQUEST"] = True
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_SECURE"] = config.SESSION_COOKIE_SECURE
    app.config["SESSION_TIMEOUT_MINUTES"] = config.SESSION_TIMEOUT_MINUTES
    app.config["LOG_LEVEL"] = config.LOG_LEVEL
    app.config["LOG_FILE"] = config.LOG_FILE
    app.url_defaults(add_static_version)
    app.after_request(add_security_headers)
    register_session_timeout(app)
    app.after_request(create_action_notification)

    app.teardown_appcontext(close_request_connection)

    csrf.init_app(app)
    limiter.init_app(app)

    @app.context_processor
    def inject_current_year():
        return {
            "current_year": datetime.now().year,
            "session_timeout_seconds": session_timeout_seconds(),
            "csp_nonce": csp_nonce,
        }

    app.register_error_handler(429, too_many_requests)

    @app.errorhandler(CSRFError)
    def csrf_error(error):
        if _wants_json():
            return _json_error(
                403,
                "csrf",
                "Your session expired or the request could not be verified.",
            )
        return render_template("errors/403.html"), 403

    @app.errorhandler(400)
    def bad_request(error):
        if _wants_json():
            return _json_error(
                400, "bad_request", "The request could not be processed."
            )
        return error

    @app.errorhandler(403)
    def forbidden(error):
        if _wants_json():
            return _json_error(
                403, "forbidden", "You do not have access to this resource."
            )
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def page_not_found(error):
        if _wants_json():
            return _json_error(
                404, "not_found", "The requested resource was not found."
            )
        return render_template("errors/404.html"), 404

    @app.errorhandler(405)
    def method_not_allowed(error):
        if _wants_json():
            return _json_error(
                405, "method_not_allowed", "That HTTP method is not allowed here."
            )
        return render_template("errors/405.html"), 405

    @app.errorhandler(413)
    def payload_too_large(error):
        if _wants_json():
            return _json_error(
                413,
                "payload_too_large",
                "The uploaded file or request is too large.",
            )
        return render_template("errors/413.html"), 413

    @app.errorhandler(500)
    def internal_server_error(error):
        original = getattr(error, "original_exception", None)
        app.logger.error(
            "Unhandled error on %s: %s",
            request.path,
            original or error,
            exc_info=original,
        )
        if _wants_json():
            return _json_error(
                500,
                "server_error",
                "Something went wrong on our side. Please try again.",
            )
        return render_template("errors/500.html"), 500

    @app.errorhandler(ProgrammingError)
    @app.errorhandler(OperationalError)
    def setup_required(error):
        code = error.args[0] if error.args else None
        if code not in (1146, 1054):
            return internal_server_error(error)

        if _wants_json():
            return _json_error(
                503,
                "setup_required",
                "The database setup is incomplete. Please contact support.",
            )
        return render_template("setup-required.html"), 503

    from app.routes.admin_routes import AdminRoutes
    admin_routes = AdminRoutes()
    admin_routes.register()  
    app.register_blueprint(admin_routes.bp)

    from app.routes.auth_routes import AuthRoutes
    auth_routes = AuthRoutes()
    auth_routes.register()
    app.register_blueprint(auth_routes.bp)

    from app.routes.dashboard_routes import DashboardRoutes
    dashboard_routes = DashboardRoutes()
    dashboard_routes.register()
    app.register_blueprint(dashboard_routes.bp)

    from app.routes.calendar_routes import CalendarRoutes
    calendar_routes = CalendarRoutes()
    calendar_routes.register()
    app.register_blueprint(calendar_routes.bp)

    from app.routes.doctor_routes import DoctorRoutes
    doctor_routes = DoctorRoutes()
    doctor_routes.register()
    app.register_blueprint(doctor_routes.bp)

    from app.routes.emergency_routes import EmergencyRoutes
    emergency_routes = EmergencyRoutes()
    emergency_routes.register()
    app.register_blueprint(emergency_routes.bp)

    from app.routes.feedback_routes import FeedbackRoutes
    feedback_routes = FeedbackRoutes()
    feedback_routes.register()
    app.register_blueprint(feedback_routes.bp)

    from app.routes.hospital_routes import HospitalRoutes
    hospital_routes = HospitalRoutes()
    hospital_routes.register()
    app.register_blueprint(hospital_routes.bp)

    from app.routes.health_history_routes import HealthHistoryRoutes
    health_history_routes = HealthHistoryRoutes()
    health_history_routes.register()
    app.register_blueprint(health_history_routes.bp)

    from app.routes.medicine_reminder_routes import MedicineReminderRoutes
    medicine_reminder_routes = MedicineReminderRoutes()
    medicine_reminder_routes.register()
    app.register_blueprint(medicine_reminder_routes.bp)

    from app.routes.map_routes import MapRoutes
    map_routes = MapRoutes()
    map_routes.register()
    app.register_blueprint(map_routes.bp)

    from app.routes.notification_routes import NotificationRoutes
    notification_routes = NotificationRoutes()
    notification_routes.register()
    app.register_blueprint(notification_routes.bp)

    from app.routes.medibot_routes import MediBotRoutes
    medibot_routes = MediBotRoutes()
    medibot_routes.register()
    app.register_blueprint(medibot_routes.bp)

    from app.routes.pages_routes import PagesRoutes
    pages_routes = PagesRoutes()
    pages_routes.register()
    app.register_blueprint(pages_routes.bp)

    from app.routes.prescription_routes import PrescriptionRoutes
    prescription_routes = PrescriptionRoutes()
    prescription_routes.register()
    app.register_blueprint(prescription_routes.bp)

    from app.routes.prescription_records_routes import PrescriptionRecordsRoutes
    prescription_records_routes = PrescriptionRecordsRoutes()
    prescription_records_routes.register()
    app.register_blueprint(prescription_records_routes.bp)

    from app.routes.profile_routes import ProfileRoutes
    profile_routes = ProfileRoutes()
    profile_routes.register()
    app.register_blueprint(profile_routes.bp)

    from app.routes.vault_routes import VaultRoutes
    vault_routes = VaultRoutes()
    vault_routes.register()
    app.register_blueprint(vault_routes.bp)

    from app.routes.portal_guard import register_admin_portal_guard
    register_admin_portal_guard(app)

    @app.cli.command("seed")
    @click.option(
        "--reset",
        is_flag=True,
        help="Delete doctors, specialties and trauma centers that are not sample data.",
    )
    def seed_command(reset):
        """Insert or update the sample doctor and trauma center data."""
        from seed import seed_database

        seed_database(reset=reset)

    configure_logging(app)

    if config.SYNC_SEED_ON_START:
        from seed import sync_seed_data

        try:
            sync_seed_data()
        except Exception:
            app.logger.exception("Seed sync failed; starting without it.")

    return app
