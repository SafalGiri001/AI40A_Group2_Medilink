from pathlib import Path

from flask import Blueprint, Flask

from app.extensions import csrf, limiter
from app.routes import EmergencyRoutes


ROOT = Path(__file__).resolve().parents[1]


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)

    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)

    return bp


def create_emergency_test_app():
    app = Flask(
        "medilink-emergency-tests",
        template_folder=str(ROOT / "app" / "templates"),
        static_folder=str(ROOT / "app" / "static"),
    )
    app.secret_key = "test-secret"
    app.config["WTF_CSRF_ENABLED"] = False
    app.config["RATELIMIT_ENABLED"] = False
    csrf.init_app(app)
    limiter.init_app(app)

    @app.context_processor
    def inject_current_year():
        return {"current_year": 2026}

    app.register_blueprint(
        _stub_blueprint(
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
    app.register_blueprint(
        _stub_blueprint(
            "auth",
            [
                ("/login", "login", "login"),
                ("/signup", "signup", "signup"),
                ("/logout", "logout", "logout"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint("dashboard", [("/dashboard", "dashboard", "dashboard")])
    )
    app.register_blueprint(
        _stub_blueprint("doctors", [("/doctors", "search", "doctors")])
    )
    app.register_blueprint(
        _stub_blueprint(
            "map",
            [
                ("/map", "facility_map", "map"),
                ("/hospitalsearch", "hospital_search", "hospitalsearch"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "hospital",
            [
                ("/hospital/<int:hospital_id>", "profile_by_id", "hospital"),
                (
                    "/hospitalprofile/trauma/<int:trauma_id>",
                    "profile_trauma",
                    "hospital-trauma",
                ),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint("profile", [("/profile", "profile", "profile")])
    )
    app.register_blueprint(
        _stub_blueprint(
            "prescriptions",
            [("/prescription-checker", "checker", "prescription-checker")],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "prescription_records",
            [("/prescriptions", "dashboard", "prescriptions")],
        )
    )
    app.register_blueprint(
        _stub_blueprint("vault", [("/vault", "vault", "vault")])
    )
    app.register_blueprint(
        _stub_blueprint(
            "health_history",
            [("/health-history", "index", "health-history")],
        )
    )

    emergency_routes = EmergencyRoutes()
    emergency_routes.register()
    app.register_blueprint(emergency_routes.bp)

    return app
