from pathlib import Path

from flask import Blueprint, Flask

from app.extensions import csrf
from app.routes.doctor_routes import DoctorRoutes
from app.routes.hospital_routes import HospitalRoutes


ROOT = Path(__file__).resolve().parents[1]


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)

    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)

    return bp


def create_profile_specialty_app():
    app = Flask(
        "medilink-profile-specialty-tests",
        template_folder=str(ROOT / "app" / "templates"),
        static_folder=str(ROOT / "app" / "static"),
    )
    app.secret_key = "test-secret"
    app.config["WTF_CSRF_ENABLED"] = False
    csrf.init_app(app)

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
                ("/first-aid", "first_aid", "first-aid"),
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
        _stub_blueprint(
            "map",
            [
                ("/map", "facility_map", "map"),
                ("/find-care", "find_care", "find-care"),
                ("/hospitalsearch", "hospital_search", "hospitalsearch"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "emergency",
            [
                ("/emergency-contact", "emergency_contact", "emergency-contact"),
                ("/emergency-support", "emergency_support", "emergency-support"),
                ("/emergencyfinder", "emergency_finder", "emergency-finder"),
                ("/emergency-qr", "emergency_qr", "emergency-qr"),
            ],
        )
    )
    app.register_blueprint(_stub_blueprint("calendar", [("/calendar", "index", "calendar")]))
    app.register_blueprint(_stub_blueprint("dashboard", [("/dashboard", "dashboard", "dashboard")]))
    app.register_blueprint(_stub_blueprint("feedback", [("/feedback", "index", "feedback")]))
    app.register_blueprint(
        _stub_blueprint("health_history", [("/health-history", "index", "health-history")])
    )
    app.register_blueprint(
        _stub_blueprint(
            "medicine_reminder", [("/medicine-reminder", "index", "medicine-reminder")]
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "prescriptions", [("/prescription-checker", "checker", "prescription-checker")]
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "prescription_records", [("/prescriptions", "dashboard", "prescriptions")]
        )
    )
    app.register_blueprint(_stub_blueprint("profile", [("/profile", "profile", "profile")]))
    app.register_blueprint(_stub_blueprint("vault", [("/vault", "vault", "vault")]))

    doctor_routes = DoctorRoutes()
    doctor_routes.register()
    app.register_blueprint(doctor_routes.bp)

    hospital_routes = HospitalRoutes()
    hospital_routes.register()
    app.register_blueprint(hospital_routes.bp)

    return app, doctor_routes.controller


def doctor_row(doctor_id, short_name, specialty, full_name=None):
    return {
        "id": doctor_id,
        "full_name": full_name or short_name,
        "short_name": short_name,
        "specialty": specialty,
        "available": True,
        "qualification": "MBBS, MD",
        "experience_label": "12 years experience",
        "hospital_name": "City General Hospital",
        "experience_years": 12,
        "opd_fee_npr": 800,
    }


def sample_hospital():
    return {
        "id": 10,
        "name": "Norvic International Hospital",
        "facility_type": "hospital",
        "is_trauma": False,
        "city": "Kathmandu",
        "overview": "Multi-specialty private hospital with 24/7 emergency care.",
        "specialty": "Cardiology, Neurology, Orthopedics",
        "address": "Thapathali, Kathmandu",
        "phone": "+977-01-5970032",
        "emergency_phone": "+977-01-5970033",
        "opd_hours": "Sun-Fri, 7:00 AM - 7:00 PM",
        "er_hours": "Open 24 hours",
        "tags": "Private · Multi-specialty",
        "services": ["Cardiology", "Neurology"],
        "latitude": 27.68994,
        "longitude": 85.3189355,
        "departments": [
            {
                "name": "Cardiology",
                "tags": "Heart care",
                "doctor": "Dr. Aarav Shrestha",
                "role": "Consultant Cardiologist",
            }
        ],
        "facilities": [{"name": "ICU", "desc": "24/7 intensive care unit"}],
    }
