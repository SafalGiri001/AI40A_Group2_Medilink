from datetime import datetime, timedelta
import logging
from logging.handlers import RotatingFileHandler
import os

import click
from flask import Flask, jsonify, render_template, request
from pymysql.err import OperationalError, ProgrammingError

import config
from app.extensions import csrf, limiter
from app.models.database import close_request_connection
from app.security import register_session_timeout, session_timeout_seconds


CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://unpkg.com; "
    "style-src 'self' 'unsafe-inline' https://unpkg.com https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com data:; "
    "img-src 'self' data: https://*.tile.openstreetmap.org https://unpkg.com; "
    "connect-src 'self' https://router.project-osrm.org "
    "https://*.tile.openstreetmap.org; "
    "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
)

SECURITY_HEADERS = {
    "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}


def add_security_headers(response):
    for header, value in SECURITY_HEADERS.items():
        response.headers.setdefault(header, value)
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


def too_many_requests(error):
    """Keep the login page for browser form posts, return JSON for API clients."""
    logging.getLogger(AUTH_LOGGER_NAME).warning(
        "Blocked request reason=rate_limit method=%s path=%s ip=%s",
        request.method,
        request.path,
        request.remote_addr,
    )
    wants_json = _request_is_api()
    if wants_json:
        return jsonify(
            {
                "errors": {
                    "rate_limit": "Too many requests. Please wait a minute and try again."
                }
            }
        ), 429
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


def create_app():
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
    app.after_request(add_security_headers)
    register_session_timeout(app)

    app.teardown_appcontext(close_request_connection)

    csrf.init_app(app)
    limiter.init_app(app)

    @app.context_processor
    def inject_current_year():
        return {
            "current_year": datetime.now().year,
            "session_timeout_seconds": session_timeout_seconds(),
        }

    app.register_error_handler(429, too_many_requests)

    @app.errorhandler(ProgrammingError)
    @app.errorhandler(OperationalError)
    def setup_required(error):
        code = error.args[0] if error.args else None
        if code not in (1146, 1054):
            raise error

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

    from app.routes.map_routes import MapRoutes
    map_routes = MapRoutes()
    map_routes.register()
    app.register_blueprint(map_routes.bp)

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
