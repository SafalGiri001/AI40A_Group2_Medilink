import re
import unittest
from datetime import date
from pathlib import Path

from flask import Blueprint, Flask

from app.extensions import csrf, limiter
from app.models.drug_interaction_model import DrugInteractionModel
from app.routes.prescription_routes import PrescriptionRoutes


ROOT = Path(__file__).resolve().parents[1]


def _stub_blueprint(name, routes):
    bp = Blueprint(name, __name__)

    for rule, endpoint, path in routes:
        bp.add_url_rule(rule, endpoint, lambda path=path: path)

    return bp


def create_prescription_app(csrf_enabled=False):
    app = Flask(
        "medilink-prescription-tests",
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
        _stub_blueprint("doctors", [("/doctors", "search", "doctors")])
    )
    app.register_blueprint(
        _stub_blueprint("calendar", [("/calendar", "index", "calendar")])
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
        _stub_blueprint("profile", [("/profile", "profile", "profile")])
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
            "medicine_reminder",
            [("/medicine-reminder", "index", "medicine-reminder")],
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
            "emergency",
            [
                ("/emergency-contact", "emergency_contact", "emergency-contact"),
                ("/emergency-support", "emergency_support", "emergency-support"),
                ("/emergencyfinder", "emergency_finder", "emergency-finder"),
                ("/emergency-qr", "emergency_qr", "emergency-qr"),
            ],
        )
    )
    app.register_blueprint(
        _stub_blueprint(
            "hospital",
            [
                ("/hospitalprofile", "profile", "hospitalprofile"),
                (
                    "/hospitalprofile/<int:hospital_id>",
                    "profile_by_id",
                    "hospitalprofile",
                ),
            ],
        )
    )

    prescription_routes = PrescriptionRoutes()
    prescription_routes.register()
    app.register_blueprint(prescription_routes.bp)

    return app, prescription_routes.controller


INTERACTION_RULES = [
    {
        "drug_a": "Warfarin",
        "drug_b": "Aspirin",
        "severity": "high",
        "description": "Taking warfarin with aspirin increases the risk of serious bleeding.",
    },
    {
        "drug_a": "Aspirin",
        "drug_b": "Ibuprofen",
        "severity": "moderate",
        "description": "Using both raises the risk of stomach bleeding.",
    },
]


class PrescriptionCheckerTests(unittest.TestCase):
    def setUp(self):
        self.app, self.controller = create_prescription_app()
        self.client = self.app.test_client()
        self.controller.user_model.find_by_id = lambda user_id: {"allergies": ""}
        self.controller.override_model.recent_for_user = lambda user_id, limit=5: []
        self.override_records = []
        self.controller.override_model.create = self._record_override

    def _record_override(self, *args):
        self.override_records.append(args)
        return len(self.override_records)

    def login_as(self, user_id=1, role=None):
        with self.client.session_transaction() as session:
            session["user_id"] = user_id
            if role:
                session["role"] = role

    def test_checker_page_requires_login(self):
        response = self.client.get("/prescription-checker")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_checker_page_renders_advisory_and_empty_state(self):
        self.login_as()
        self.controller.prescription_model.active_for_user = lambda user_id: []

        response = self.client.get("/prescription-checker")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("Always consult a healthcare professional", html)
        self.assertIn("No active prescriptions are recorded for your account yet.", html)
        self.assertIn('id="conflictCheckForm"', html)
        self.assertIn("window.CSRF_TOKEN", html)

    def test_checker_page_lists_active_prescriptions(self):
        self.login_as()
        self.controller.prescription_model.active_for_user = lambda user_id: [
            {
                "id": 1,
                "medicine_name": "Aspirin",
                "dosage": "75 mg",
                "frequency": "Once daily",
                "instructions": "Take after food",
                "prescribed_date": date(2026, 12, 1),
            }
        ]

        response = self.client.get("/prescription-checker")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("Aspirin", html)
        self.assertIn("75 mg", html)
        self.assertIn("Take after food", html)
        self.assertNotIn("No active prescriptions are recorded", html)

    def test_checker_page_lists_known_allergies(self):
        self.login_as()
        self.controller.prescription_model.active_for_user = lambda user_id: []
        self.controller.user_model.find_by_id = lambda user_id: {
            "allergies": "Penicillin, Aspirin"
        }

        response = self.client.get("/prescription-checker")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("Known allergies", html)
        self.assertIn('class="allergy-tag">Penicillin</span>', html)
        self.assertIn('class="allergy-tag">Aspirin</span>', html)

    def test_api_check_requires_login(self):
        response = self.client.post(
            "/api/prescriptions/check", json={"medicine": "Warfarin"}
        )

        self.assertEqual(response.status_code, 401)
        self.assertIn("log in", response.get_json()["error"].lower())

    def test_api_check_rejects_overlong_medicine_name(self):
        self.login_as()

        response = self.client.post(
            "/api/prescriptions/check", json={"medicine": "x" * 151}
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("150", response.get_json()["error"])

    def test_api_check_alerts_conflict_and_identifies_medicines(self):
        self.login_as()
        self.controller.prescription_model.active_for_user = lambda user_id: [
            {
                "id": 1,
                "medicine_name": "Aspirin",
                "dosage": "75 mg",
                "prescribed_date": date(2026, 12, 1),
            }
        ]
        self.controller.interaction_model.all_rules = lambda: INTERACTION_RULES

        response = self.client.post(
            "/api/prescriptions/check", json={"medicine": "warfarin"}
        )

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["has_conflicts"])
        self.assertEqual(data["checked_medicine"], "warfarin")
        self.assertEqual(len(data["conflicts"]), 1)

        conflict = data["conflicts"][0]
        self.assertEqual(set(conflict["medicines"]), {"Aspirin", "warfarin"})
        self.assertEqual(conflict["severity"], "high")
        self.assertEqual(conflict["severity_label"], "High risk")
        self.assertIn("bleeding", conflict["description"])
        self.assertIn("consult a healthcare professional", data["advisory"].lower())
        self.assertEqual(data["active_prescriptions"][0]["prescribed_date"], "2026-12-01")

    def test_api_check_reports_no_conflicts_for_unrelated_medicine(self):
        self.login_as()
        self.controller.prescription_model.active_for_user = lambda user_id: [
            {
                "id": 1,
                "medicine_name": "Aspirin",
                "dosage": "75 mg",
                "prescribed_date": date(2026, 12, 1),
            }
        ]
        self.controller.interaction_model.all_rules = lambda: INTERACTION_RULES

        response = self.client.post(
            "/api/prescriptions/check", json={"medicine": "Paracetamol"}
        )

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertFalse(data["has_conflicts"])
        self.assertEqual(data["conflicts"], [])
        self.assertIn("consult a healthcare professional", data["advisory"].lower())

    def test_api_check_without_medicine_or_prescriptions_reports_empty_state(self):
        self.login_as()
        self.controller.prescription_model.active_for_user = lambda user_id: []

        response = self.client.post(
            "/api/prescriptions/check", json={"medicine": ""}
        )

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertFalse(data["has_conflicts"])
        self.assertIn("No active prescriptions", data["message"])

    def test_api_check_flags_recorded_allergy_match(self):
        self.login_as()
        self.controller.prescription_model.active_for_user = lambda user_id: []
        self.controller.interaction_model.all_rules = lambda: INTERACTION_RULES
        self.controller.user_model.find_by_id = lambda user_id: {
            "allergies": "Aspirin"
        }

        response = self.client.post(
            "/api/prescriptions/check", json={"medicine": "Ecosprin 75mg"}
        )

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["has_conflicts"])
        self.assertEqual(data["known_allergies"], ["Aspirin"])
        self.assertEqual(len(data["allergy_alerts"]), 1)

        alert = data["allergy_alerts"][0]
        self.assertEqual(alert["medicine"], "Ecosprin 75mg")
        self.assertEqual(alert["allergy"], "Aspirin")
        self.assertEqual(alert["severity"], "high")
        self.assertEqual(alert["severity_label"], "Allergy alert")
        self.assertIn("allergy", alert["description"].lower())

    def test_api_check_reports_no_allergy_alert_for_unrelated_medicine(self):
        self.login_as()
        self.controller.prescription_model.active_for_user = lambda user_id: []
        self.controller.interaction_model.all_rules = lambda: INTERACTION_RULES
        self.controller.user_model.find_by_id = lambda user_id: {
            "allergies": "Aspirin"
        }

        response = self.client.post(
            "/api/prescriptions/check", json={"medicine": "Paracetamol"}
        )

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["allergy_alerts"], [])
        self.assertFalse(data["has_conflicts"])

    def test_checker_page_enables_override_only_for_authorized_roles(self):
        self.controller.prescription_model.active_for_user = lambda user_id: []
        self.login_as(role="admin")

        html = self.client.get("/prescription-checker").get_data(as_text=True)
        self.assertIn("window.CAN_OVERRIDE = true", html)

        with self.client.session_transaction() as session:
            session["role"] = "user"
        html = self.client.get("/prescription-checker").get_data(as_text=True)
        self.assertIn("window.CAN_OVERRIDE = false", html)

    def test_checker_page_lists_recent_overrides(self):
        self.login_as(role="admin")
        self.controller.prescription_model.active_for_user = lambda user_id: []
        self.controller.override_model.recent_for_user = lambda user_id, limit=5: [
            {
                "id": 1,
                "practitioner_role": "admin",
                "medicines": ["Warfarin", "Aspirin"],
                "justification": "Benefit outweighs risk with INR monitoring.",
                "created_at": "2026-12-17 10:00:00",
            }
        ]

        response = self.client.get("/prescription-checker")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("Recent clinical overrides", html)
        self.assertIn("Warfarin, Aspirin", html)
        self.assertIn("Benefit outweighs risk with INR monitoring.", html)

    def test_api_check_without_csrf_token_is_rejected(self):
        app, controller = create_prescription_app(csrf_enabled=True)
        controller.prescription_model.active_for_user = lambda user_id: []
        controller.user_model.find_by_id = lambda user_id: {"allergies": ""}
        controller.override_model.recent_for_user = lambda user_id, limit=5: []
        client = app.test_client()
        with client.session_transaction() as session:
            session["user_id"] = 1

        response = client.post(
            "/api/prescriptions/check", json={"medicine": "Warfarin"}
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("CSRF", response.get_data(as_text=True))

    def test_api_check_with_csrf_token_is_accepted(self):
        app, controller = create_prescription_app(csrf_enabled=True)
        controller.prescription_model.active_for_user = lambda user_id: []
        controller.interaction_model.all_rules = lambda: INTERACTION_RULES
        controller.user_model.find_by_id = lambda user_id: {"allergies": ""}
        controller.override_model.recent_for_user = lambda user_id, limit=5: []
        client = app.test_client()
        with client.session_transaction() as session:
            session["user_id"] = 1

        page = client.get("/prescription-checker")
        token = re.search(
            r'window\.CSRF_TOKEN = "([^"]+)"', page.get_data(as_text=True)
        ).group(1)
        response = client.post(
            "/api/prescriptions/check",
            json={"medicine": "Warfarin"},
            headers={"X-CSRFToken": token},
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.get_json()["has_conflicts"])

    def test_find_conflicts_normalizes_names_and_dedupes_pairs(self):
        rules = [
            {
                "drug_a": "Warfarin",
                "drug_b": "Aspirin",
                "severity": "high",
                "description": "Bleeding risk.",
            },
            {
                "drug_a": "aspirin",
                "drug_b": "warfarin",
                "severity": "moderate",
                "description": "Duplicate pair.",
            },
        ]

        conflicts = DrugInteractionModel().find_conflicts(
            ["  ASPIRIN ", "warfarin", "Warfarin"], rules=rules
        )

        self.assertEqual(len(conflicts), 1)
        self.assertEqual(set(conflicts[0]["medicines"]), {"ASPIRIN", "warfarin"})
        self.assertEqual(conflicts[0]["severity"], "high")

    def test_find_conflicts_ignores_single_or_unrelated_medicines(self):
        model = DrugInteractionModel()

        self.assertEqual(
            model.find_conflicts(["Aspirin", "Paracetamol"], rules=INTERACTION_RULES),
            [],
        )
        self.assertEqual(
            model.find_conflicts(["Aspirin"], rules=INTERACTION_RULES), []
        )

    def test_find_conflicts_sorts_high_risk_first(self):
        conflicts = DrugInteractionModel().find_conflicts(
            ["Aspirin", "Ibuprofen", "Warfarin"], rules=INTERACTION_RULES
        )

        self.assertEqual(len(conflicts), 2)
        self.assertEqual(conflicts[0]["severity"], "high")
        self.assertEqual(conflicts[1]["severity"], "moderate")

    def test_checker_page_offers_medicine_suggestions_and_second_field(self):
        self.login_as()
        self.controller.prescription_model.active_for_user = lambda user_id: []
        self.controller.interaction_model.all_rules = lambda: INTERACTION_RULES

        response = self.client.get("/prescription-checker")

        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('id="medicineNameB"', html)
        self.assertIn('id="medicineSuggestions"', html)
        self.assertIn('value="Warfarin"', html)
        self.assertIn('value="Ibuprofen"', html)

    def test_canonical_name_strips_strengths_forms_and_aliases(self):
        model = DrugInteractionModel()

        self.assertEqual(model.canonical_name("Tab. Warfarin 5 mg"), "warfarin")
        self.assertEqual(model.canonical_name("Coumadin"), "warfarin")
        self.assertEqual(model.canonical_name("Dolo 650"), "paracetamol")
        self.assertEqual(model.canonical_name("Calcium 500mg"), "calcium carbonate")
        self.assertEqual(model.canonical_name(""), "")

    def test_find_conflicts_matches_aliases_and_dosage_text(self):
        conflicts = DrugInteractionModel().find_conflicts(
            ["Coumadin 5 mg", "Ecosprin 75mg"], rules=INTERACTION_RULES
        )

        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0]["severity"], "high")
        self.assertEqual(
            set(conflicts[0]["medicines"]), {"Coumadin 5 mg", "Ecosprin 75mg"}
        )

    def test_unknown_names_flags_unlisted_medicines(self):
        unknown = DrugInteractionModel().unknown_names(
            ["Warfarin 5 mg", "Zinc Gluconate 50mg", "Coumadin", "Vitamin Z"],
            rules=INTERACTION_RULES,
        )

        self.assertEqual(unknown, ["Zinc Gluconate 50mg", "Vitamin Z"])

    def test_find_allergy_alerts_matches_aliases_and_dedupes(self):
        alerts = DrugInteractionModel().find_allergy_alerts(
            ["Coumadin 5 mg", "Warfarin", "Paracetamol"],
            "Warfarin; warfarin, Aspirin",
        )

        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["medicine"], "Coumadin 5 mg")
        self.assertEqual(alerts[0]["allergy"], "Warfarin")

    def test_find_allergy_alerts_matches_partial_allergy_names(self):
        alerts = DrugInteractionModel().find_allergy_alerts(
            ["Penicillin V 250mg"], "Penicillin"
        )

        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["allergy"], "Penicillin")

    def test_suggestion_names_lists_unique_rule_medicines(self):
        suggestions = DrugInteractionModel().suggestion_names(
            rules=INTERACTION_RULES
        )

        self.assertEqual(suggestions, ["Aspirin", "Ibuprofen", "Warfarin"])

    def test_api_check_compares_two_typed_medicines_without_prescriptions(self):
        self.login_as()
        self.controller.prescription_model.active_for_user = lambda user_id: []
        self.controller.interaction_model.all_rules = lambda: INTERACTION_RULES

        response = self.client.post(
            "/api/prescriptions/check",
            json={"medicine": "Warfarin 5 mg", "medicine_b": "Aspirin 75mg"},
        )

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["has_conflicts"])
        self.assertEqual(len(data["conflicts"]), 1)
        self.assertEqual(data["conflicts"][0]["severity"], "high")
        self.assertEqual(
            set(data["conflicts"][0]["medicines"]),
            {"Warfarin 5 mg", "Aspirin 75mg"},
        )
        self.assertEqual(data["checked_medicine_b"], "Aspirin 75mg")
        self.assertEqual(data["unknown_medicines"], [])

    def test_api_check_flags_unknown_medicines_instead_of_safe_message(self):
        self.login_as()
        self.controller.prescription_model.active_for_user = lambda user_id: []
        self.controller.interaction_model.all_rules = lambda: INTERACTION_RULES

        response = self.client.post(
            "/api/prescriptions/check",
            json={"medicine": "Zinc Gluconate 50mg", "medicine_b": "Warfarin 5 mg"},
        )

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertFalse(data["has_conflicts"])
        self.assertEqual(data["conflicts"], [])
        self.assertEqual(data["unknown_medicines"], ["Zinc Gluconate 50mg"])
        self.assertIn("No interaction data is available", data["message"])
        self.assertIn("cannot assess", data["message"])
        self.assertIn("consult a healthcare professional", data["advisory"].lower())

    def test_api_check_reports_conflicts_and_unknown_medicines_together(self):
        self.login_as()
        self.controller.prescription_model.active_for_user = lambda user_id: [
            {
                "id": 1,
                "medicine_name": "Zinc Gluconate",
                "dosage": "50 mg",
                "prescribed_date": date(2026, 12, 1),
            }
        ]
        self.controller.interaction_model.all_rules = lambda: INTERACTION_RULES

        response = self.client.post(
            "/api/prescriptions/check",
            json={"medicine": "Warfarin", "medicine_b": "Aspirin"},
        )

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["has_conflicts"])
        self.assertEqual(len(data["conflicts"]), 1)
        self.assertEqual(data["unknown_medicines"], ["Zinc Gluconate"])

    def test_api_check_rejects_overlong_second_medicine_name(self):
        self.login_as()

        response = self.client.post(
            "/api/prescriptions/check",
            json={"medicine": "Warfarin", "medicine_b": "x" * 151},
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("150", response.get_json()["error"])

    def test_api_check_accepts_a_list_of_medicines(self):
        self.login_as()
        self.controller.prescription_model.active_for_user = lambda user_id: []
        self.controller.interaction_model.all_rules = lambda: INTERACTION_RULES

        response = self.client.post(
            "/api/prescriptions/check",
            json={"medicines": ["Warfarin 5 mg", "Aspirin 75mg"]},
        )

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["has_conflicts"])
        self.assertEqual(len(data["conflicts"]), 1)
        self.assertEqual(data["conflicts"][0]["severity"], "high")
        self.assertEqual(
            set(data["conflicts"][0]["medicines"]),
            {"Warfarin 5 mg", "Aspirin 75mg"},
        )

    def test_api_check_compares_a_medicine_list_with_active_prescriptions(self):
        self.login_as()
        self.controller.prescription_model.active_for_user = lambda user_id: [
            {
                "id": 1,
                "medicine_name": "Aspirin",
                "dosage": "75 mg",
                "prescribed_date": date(2026, 12, 1),
            }
        ]
        self.controller.interaction_model.all_rules = lambda: INTERACTION_RULES

        response = self.client.post(
            "/api/prescriptions/check",
            json={"medicines": ["Ibuprofen 200 mg"]},
        )

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["has_conflicts"])
        self.assertEqual(
            set(data["conflicts"][0]["medicines"]),
            {"Aspirin", "Ibuprofen 200 mg"},
        )

    def test_api_check_rejects_bad_medicine_lists(self):
        self.login_as()

        invalid_payloads = [
            ({"medicines": "Warfarin"}, "list"),
            ({"medicines": ["x" * 151]}, "150"),
            ({"medicines": ["Aspirin"] * 21}, "20"),
        ]

        for payload, expected in invalid_payloads:
            with self.subTest(payload=str(payload)[:40]):
                response = self.client.post(
                    "/api/prescriptions/check", json=payload
                )

                self.assertEqual(response.status_code, 400)
                self.assertIn(expected, response.get_json()["error"])

    def test_override_api_requires_login(self):
        response = self.client.post(
            "/api/prescriptions/check/override",
            json={"medicine": "Warfarin", "justification": "Clinical reason."},
        )

        self.assertEqual(response.status_code, 401)
        self.assertIn("log in", response.get_json()["error"].lower())

    def test_override_api_rejects_non_practitioner_roles(self):
        self.login_as(role="user")

        response = self.client.post(
            "/api/prescriptions/check/override",
            json={"medicine": "Warfarin", "justification": "Clinical reason."},
        )

        self.assertEqual(response.status_code, 403)
        self.assertIn(
            "authorized practitioner", response.get_json()["error"].lower()
        )

    def test_override_api_requires_justification(self):
        self.login_as(role="admin")
        self.controller.prescription_model.active_for_user = lambda user_id: []
        self.controller.interaction_model.all_rules = lambda: INTERACTION_RULES

        response = self.client.post(
            "/api/prescriptions/check/override",
            json={
                "medicine": "Warfarin",
                "medicine_b": "Aspirin",
                "justification": "   ",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("justification", response.get_json()["error"].lower())

    def test_override_api_rejects_overlong_justification(self):
        self.login_as(role="admin")

        response = self.client.post(
            "/api/prescriptions/check/override",
            json={
                "medicine": "Warfarin",
                "medicine_b": "Aspirin",
                "justification": "x" * 501,
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("500", response.get_json()["error"])

    def test_override_api_rejects_when_no_alert_exists(self):
        self.login_as(role="admin")
        self.controller.prescription_model.active_for_user = lambda user_id: []
        self.controller.interaction_model.all_rules = lambda: INTERACTION_RULES

        response = self.client.post(
            "/api/prescriptions/check/override",
            json={
                "medicine": "Paracetamol",
                "justification": "Patient reports no problems.",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("no conflict", response.get_json()["error"].lower())
        self.assertEqual(self.override_records, [])

    def test_authorized_practitioner_records_override_with_justification(self):
        self.login_as(role="admin")
        self.controller.prescription_model.active_for_user = lambda user_id: []
        self.controller.interaction_model.all_rules = lambda: INTERACTION_RULES

        response = self.client.post(
            "/api/prescriptions/check/override",
            json={
                "medicine": "Warfarin 5 mg",
                "medicine_b": "Aspirin 75mg",
                "justification": "Concurrent use is indicated with INR monitoring.",
            },
        )

        self.assertEqual(response.status_code, 201)
        data = response.get_json()
        self.assertIn("Override recorded", data["message"])
        self.assertEqual(
            data["override"]["medicines"], ["Warfarin 5 mg", "Aspirin 75mg"]
        )
        self.assertEqual(
            data["override"]["justification"],
            "Concurrent use is indicated with INR monitoring.",
        )
        self.assertEqual(len(self.override_records), 1)

        user_id, practitioner_id, role, medicines, alerts, justification = (
            self.override_records[0]
        )
        self.assertEqual((user_id, practitioner_id, role), (1, 1, "admin"))
        self.assertEqual(medicines, ["Warfarin 5 mg", "Aspirin 75mg"])
        self.assertEqual(alerts[0]["severity"], "high")
        self.assertEqual(
            justification, "Concurrent use is indicated with INR monitoring."
        )

    def test_api_check_accepts_null_medicine_fields_as_empty(self):
        self.login_as()
        self.controller.prescription_model.active_for_user = lambda user_id: []

        response = self.client.post(
            "/api/prescriptions/check",
            json={"medicine": None, "medicine_b": None},
        )

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["checked_medicine"], "")
        self.assertEqual(data["checked_medicine_b"], "")

    def test_api_check_rejects_non_text_medicine_inputs(self):
        self.login_as()
        self.controller.prescription_model.active_for_user = lambda user_id: []

        cases = (
            ({"medicine": 123}, "text"),
            ({"medicine_b": ["Aspirin"]}, "text"),
            ({"medicines": ["Warfarin", 42]}, "text"),
        )
        for payload, expected in cases:
            with self.subTest(payload=payload):
                response = self.client.post("/api/prescriptions/check", json=payload)
                self.assertEqual(response.status_code, 400)
                self.assertIn(expected, response.get_json()["error"].lower())


if __name__ == "__main__":
    unittest.main()
