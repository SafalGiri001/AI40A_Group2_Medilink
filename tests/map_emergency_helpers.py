from pathlib import Path

from flask import Blueprint, Flask

from app.extensions import csrf
from app.routes.emergency_routes import EmergencyRoutes
from app.routes.hospital_routes import HospitalRoutes
from app.routes.map_routes import MapRoutes


ROOT = Path(__file__).resolve().parents[1]


def _stub_nav_endpoints(app):
    auth = Blueprint("auth", __name__)
    auth.add_url_rule("/login", "login", lambda: "login")
    auth.add_url_rule("/signup", "signup", lambda: "signup")
    auth.add_url_rule("/logout", "logout", lambda: "logout")
    app.register_blueprint(auth)

    pages = Blueprint("pages", __name__)
    for rule, endpoint in (
        ("/", "home"),
        ("/about", "about"),
        ("/contact", "contact"),
        ("/privacy-policy", "privacy"),
        ("/terms-of-use", "terms"),
        ("/first-aid", "first_aid"),
    ):
        pages.add_url_rule(rule, endpoint, lambda endpoint=endpoint: endpoint)
    app.register_blueprint(pages)

    for name, rule, endpoint in (
        ("calendar", "/calendar", "index"),
        ("dashboard", "/dashboard", "dashboard"),
        ("doctors", "/doctors", "search"),
        ("feedback", "/feedback", "index"),
        ("health_history", "/health-history", "index"),
        ("medicine_reminder", "/medicine-reminder", "index"),
        ("prescriptions", "/prescription-checker", "checker"),
        ("prescription_records", "/prescriptions", "dashboard"),
        ("profile", "/profile", "profile"),
        ("vault", "/vault", "vault"),
    ):
        bp = Blueprint(name, __name__)
        bp.add_url_rule(rule, endpoint, lambda name=name: name)
        app.register_blueprint(bp)


def create_map_emergency_app():
    app = Flask(
        "medilink-map-emergency-flow-tests",
        template_folder=str(ROOT / "app" / "templates"),
        static_folder=str(ROOT / "app" / "static"),
    )
    app.secret_key = "test-secret"
    app.config["WTF_CSRF_ENABLED"] = False
    csrf.init_app(app)
    app.context_processor(lambda: {"current_year": 2026})
    _stub_nav_endpoints(app)

    for routes_class in (MapRoutes, EmergencyRoutes, HospitalRoutes):
        routes = routes_class()
        routes.register()
        app.register_blueprint(routes.bp)

    return app
