from pathlib import Path

from flask import Blueprint, Flask

from app.extensions import csrf, limiter
from app.routes import DoctorRoutes


ROOT = Path(__file__).resolve().parents[1]


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)

    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)

    return bp


def create_doctor_app(csrf_enabled=False):
    app = Flask(
        "medilink-us29-tests",
        template_folder=str(ROOT / "app" / "templates"),
        static_folder=str(ROOT / "app" / "static"),
    )
    app.secret_key = "test-secret"
    app.config["WTF_CSRF_ENABLED"] = csrf_enabled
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
    app.register_blueprint(_stub_blueprint("map", [("/map", "facility_map", "map"), ("/hospitalsearch", "hospital_search", "hospitalsearch")]))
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
        _stub_blueprint(
            "health_history",
            [("/health-history", "index", "health-history")],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "emergency",
            [
                ("/emergency-contact", "emergency_contact", "emergency-contact"),
                ("/emergency-support", "emergency_support", "emergency-support"),
                ("/emergency-qr", "emergency_qr", "emergency-qr"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint("vault", [("/vault", "vault", "vault")])
    )
    app.register_blueprint(
        _stub_blueprint(
            "dashboard",
            [("/dashboard", "dashboard", "dashboard")],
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

    doctor_routes = DoctorRoutes()
    doctor_routes.register()
    app.register_blueprint(doctor_routes.bp)
    return app, doctor_routes.controller

def sample_profile():
    return {
        "doctor": {
            "id": 1,
            "full_name": "Dr. Demo Doctor",
            "short_name": "Dr. Demo Doctor",
            "specialty": "General Medicine",
            "hospital_name": "Demo Hospital",
            "rating": 4.8,
            "review_count": 0,
            "experience_label": "10 years experience",
            "nmc_reg_no": "NMC-01",
            "license_no": "LIC-01",
            "languages": "English, Nepali",
            "bio": "Demo bio.",
            "image_url": "/static/images/doctors/default-doctor.svg",
            "opd_fee_usd": 20,
            "opd_fee_npr": 600,
            "followup_fee_usd": 12,
            "followup_fee_npr": 360,
            "followup_days": 10,
            "clinic_department": "Outpatient Department",
            "clinic_phone_primary": "01-0000000",
            "clinic_phone_local": "100",
            "clinic_hours": "Sun-Fri, 9:00 AM - 4:00 PM",
        },
        "specialties": ["General Medicine"],
        "education": [
            {"icon_name": "graduation-cap", "credential_text": "MBBS"}
        ],
        "insurances": [],
        "reviews": [],
        "dates": [
            {
                "slot_date": "2099-01-01",
                "slot_month": "January",
                "slot_day": "1",
                "slot_month_short": "Jan",
                "slots": [
                    {
                        "id": 11,
                        "slot_time": "09:00 AM",
                        "status": "available",
                        "consultation_type": "In-person OPD",
                    },
                    {
                        "id": 12,
                        "slot_time": "10:30 AM",
                        "status": "booked",
                        "consultation_type": "Online / Virtual Consultation",
                    },
                    {
                        "id": 13,
                        "slot_time": "01:30 PM",
                        "status": "unavailable",
                        "consultation_type": "In-person OPD",
                    },
                ],
            }
        ],
    }



class FakeDatabase:
    def __init__(self, one_rows=None, all_rows=None, affected=1, lastrowid=77):
        self.one_rows = list(one_rows or [])
        self.all_rows = list(all_rows or [])
        self.affected = affected
        self.lastrowid = lastrowid
        self.calls = []
        self.in_transaction = False
        self.commits = 0
        self.rollbacks = 0
        self.auto_commits = 0

    def fetch_one(self, query, params=None):
        self.calls.append(("fetch_one", query, params))
        if "ROW_COUNT" in query:
            return {"affected": self.affected}
        return self.one_rows.pop(0) if self.one_rows else None

    def fetch_all(self, query, params=None):
        self.calls.append(("fetch_all", query, params))
        return self.all_rows.pop(0) if self.all_rows else []

    def execute(self, query, params=None):
        self.calls.append(("execute", query, params))
        if not self.in_transaction:
            self.auto_commits += 1
        return self.lastrowid

    def transaction(self):
        db = self

        class _Transaction:
            def __enter__(self):
                db.in_transaction = True
                db.calls.append(("transaction_enter", "", None))
                return db

            def __exit__(self, exc_type, exc, tb):
                db.in_transaction = False
                if exc_type is None:
                    db.commits += 1
                else:
                    db.rollbacks += 1
                return False

        return _Transaction()

    def close(self):
        pass


