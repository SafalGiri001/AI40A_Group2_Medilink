from datetime import timedelta
from pathlib import Path

from flask import Blueprint, Flask

import config
from app import add_security_headers, csp_nonce
from app.extensions import csrf, limiter
from app.routes.admin_routes import AdminRoutes
from app.routes.auth_routes import AuthRoutes
from app.routes.dashboard_routes import DashboardRoutes
from app.routes.doctor_routes import DoctorRoutes
from app.routes.emergency_routes import EmergencyRoutes


ROOT = Path(__file__).resolve().parents[1]


def stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)

    for route in routes:
        rule, endpoint = route[0], route[1]
        response = route[2] if len(route) > 2 else ""
        bp.add_url_rule(rule, endpoint, lambda response=response: response)

    return bp


def inject_current_year():
    return {"current_year": 2026, "csp_nonce": csp_nonce}


def create_auth_test_app():
    app = Flask(
        "medilink-auth-tests",
        template_folder=str(ROOT / "app" / "templates"),
        static_folder=str(ROOT / "app" / "static"),
    )
    app.secret_key = "test-secret"
    app.config["WTF_CSRF_ENABLED"] = False
    app.config["RATELIMIT_ENABLED"] = False
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(
        days=config.REMEMBER_SESSION_DAYS
    )
    app.config["SESSION_REFRESH_EACH_REQUEST"] = True
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    csrf.init_app(app)
    limiter.init_app(app)
    app.after_request(add_security_headers)

    app.context_processor(inject_current_year)

    app.register_blueprint(
        stub_blueprint(
            "pages",
            [
                ("/", "home", "home"),
                ("/about", "about", "about"),
                ("/contact", "contact", "contact"),
                ("/privacy-policy", "privacy", "privacy"),
                ("/terms-of-use", "terms", "terms"),
                ("/first-aid", "first_aid", "first_aid"),
            ],
        )
    )
    doctor_routes = DoctorRoutes()
    doctor_routes.register()
    app.register_blueprint(doctor_routes.bp)
    app.register_blueprint(
        stub_blueprint(
            "map",
            [
                ("/map", "facility_map", "map"),
                ("/hospitalsearch", "hospital_search", "hospitalsearch"),
            ],
        )
    )
    app.register_blueprint(
        stub_blueprint(
            "hospital",
            [
                ("/hospitalprofile/<hospital_id>", "profile_by_id", "hospital"),
                (
                    "/hospitalprofile/trauma/<int:trauma_id>",
                    "profile_trauma",
                    "hospital-trauma",
                ),
            ],
        )
    )
    app.register_blueprint(
        stub_blueprint("profile", [("/profile", "profile", "profile")])
    )
    app.register_blueprint(
        stub_blueprint(
            "prescriptions",
            [("/prescription-checker", "checker", "prescription-checker")],
        )
    )
    app.register_blueprint(stub_blueprint("vault", [("/vault", "vault", "vault")]))
    app.register_blueprint(
        stub_blueprint(
            "prescription_records",
            [("/prescriptions", "dashboard", "prescriptions")],
        )
    )
    app.register_blueprint(
        stub_blueprint(
            "health_history",
            [("/health-history", "index", "health-history")],
        )
    )
    app.register_blueprint(
        stub_blueprint("calendar", [("/calendar", "index", "calendar")])
    )
    app.register_blueprint(
        stub_blueprint("feedback", [("/feedback", "index", "feedback")])
    )
    app.register_blueprint(
        stub_blueprint(
            "medicine_reminder",
            [("/medicine-reminder", "index", "medicine-reminder")],
        )
    )

    auth_routes = AuthRoutes()
    auth_routes.register()
    app.register_blueprint(auth_routes.bp)

    dashboard_routes = DashboardRoutes()
    dashboard_routes.register()
    app.register_blueprint(dashboard_routes.bp)

    admin_routes = AdminRoutes()
    admin_routes.register()
    app.register_blueprint(admin_routes.bp)

    emergency_routes = EmergencyRoutes()
    emergency_routes.register()
    app.register_blueprint(emergency_routes.bp)

    return app, auth_routes.controller
