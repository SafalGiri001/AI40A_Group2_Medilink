from datetime import datetime, timedelta
import click
from flask import Flask, current_app, jsonify, render_template, request, session
from pymysql.err import ProgrammingError

import config
from app.extensions import csrf, limiter
from app.models.database import close_request_connection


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


def too_many_requests(error):
    """Keep the login page for browser form posts, return JSON for API clients."""
    wants_json = (
        request.path.startswith("/api/")
        or request.accept_mimetypes.best == "application/json"
    )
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
    app.after_request(add_security_headers)
    app.after_request(create_action_notification)

    app.teardown_appcontext(close_request_connection)

    csrf.init_app(app)
    limiter.init_app(app)

    @app.context_processor
    def inject_current_year():
        return {"current_year": datetime.now().year}

    app.register_error_handler(429, too_many_requests)

    @app.errorhandler(ProgrammingError)
    def missing_table(error):
        if error.args[0] != 1146:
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

    from app.routes.notification_routes import NotificationRoutes
    notification_routes = NotificationRoutes()
    notification_routes.register()
    app.register_blueprint(notification_routes.bp)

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

    if config.SYNC_SEED_ON_START:
        from seed import sync_seed_data

        try:
            sync_seed_data()
        except Exception:
            app.logger.exception("Seed sync failed; starting without it.")

    return app
