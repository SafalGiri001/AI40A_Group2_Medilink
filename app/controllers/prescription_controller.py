from flask import jsonify, render_template, request

from app.controllers.base_controller import BaseController
from app.models.conflict_override_model import ConflictOverrideModel
from app.models.drug_interaction_model import DrugInteractionModel
from app.models.prescription_model import PrescriptionModel
from app.models.user_model import UserModel

CONSULT_ADVISORY = (
    "Always consult a healthcare professional (doctor or pharmacist) before "
    "starting, stopping, or combining medicines."
)
MAX_CHECK_MEDICINES = 20
MAX_JUSTIFICATION = 500
PRACTITIONER_ROLES = {"admin", "doctor", "practitioner"}


class PrescriptionController(BaseController):
    def __init__(self):
        self.prescription_model = PrescriptionModel()
        self.interaction_model = DrugInteractionModel()
        self.user_model = UserModel()
        self.override_model = ConflictOverrideModel()

    def _known_allergies(self):
        user = self.user_model.find_by_id(self.get_current_user_id()) or {}
        return [
            display
            for display, _ in self.interaction_model.allergy_terms(
                user.get("allergies", "")
            )
        ]

    def _can_override(self):
        return self.get_current_role() in PRACTITIONER_ROLES

    @staticmethod
    def _parse_medicine_inputs(data):
        raw_medicine = data.get("medicine")
        raw_medicine_b = data.get("medicine_b")
        if raw_medicine is not None and not isinstance(raw_medicine, str):
            return None, (jsonify({"error": "Medicine name must be text."}), 400)
        if raw_medicine_b is not None and not isinstance(raw_medicine_b, str):
            return None, (jsonify({"error": "Medicine name must be text."}), 400)
        medicine = (raw_medicine or "").strip()
        medicine_b = (raw_medicine_b or "").strip()
        if len(medicine) > 150:
            return None, (
                jsonify(
                    {"error": "Medicine name must be 150 characters or fewer."}
                ),
                400,
            )
        if len(medicine_b) > 150:
            return None, (
                jsonify(
                    {
                        "error": "Second medicine name must be 150 characters or fewer."
                    }
                ),
                400,
            )

        raw_medicines = data.get("medicines")
        medicines = []
        if raw_medicines is not None:
            if not isinstance(raw_medicines, list):
                return None, (
                    jsonify(
                        {"error": "medicines must be a list of medicine names."}
                    ),
                    400,
                )
            if len(raw_medicines) > MAX_CHECK_MEDICINES:
                return None, (
                    jsonify(
                        {
                            "error": f"You can check up to {MAX_CHECK_MEDICINES} "
                            "medicines at once."
                        }
                    ),
                    400,
                )
            for item in raw_medicines:
                if item is not None and not isinstance(item, str):
                    return None, (jsonify({"error": "Medicine names must be text."}), 400)
                name = (item or "").strip()
                if len(name) > 150:
                    return None, (
                        jsonify(
                            {"error": "Medicine name must be 150 characters or fewer."}
                        ),
                        400,
                    )
                if name:
                    medicines.append(name)

        return (medicine, medicine_b, medicines), None

    def checker(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to use the prescription conflict checker.",
                "error",
                "auth.login",
            )

        user_id = self.get_current_user_id()
        prescriptions = self.prescription_model.active_for_user(user_id)
        return render_template(
            "prescription-checker.html",
            prescriptions=prescriptions,
            known_allergies=self._known_allergies(),
            suggested_medicines=self.interaction_model.suggestion_names(),
            advisory=CONSULT_ADVISORY,
            can_override=self._can_override(),
            recent_overrides=self.override_model.recent_for_user(user_id),
        )

    def api_check(self):
        if not self.is_logged_in():
            return jsonify({"error": "Please log in to check prescriptions."}), 401

        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            data = {}

        parsed, error = self._parse_medicine_inputs(data)
        if error:
            return error
        medicine, medicine_b, medicines = parsed

        prescriptions = self.prescription_model.active_for_user(
            self.get_current_user_id()
        )
        active_names = [row["medicine_name"] for row in prescriptions]
        entered_names = [
            name for name in [medicine, medicine_b, *medicines] if name
        ]
        known_allergies = self._known_allergies()

        if not entered_names and not active_names:
            return jsonify({
                "checked_medicine": "",
                "checked_medicine_b": "",
                "active_prescriptions": [],
                "conflicts": [],
                "has_conflicts": False,
                "allergy_alerts": [],
                "known_allergies": known_allergies,
                "unknown_medicines": [],
                "advisory": CONSULT_ADVISORY,
                "message": "No active prescriptions are recorded for your account yet.",
            })

        rules = self.interaction_model.all_rules()
        names_to_check = active_names + entered_names
        conflicts = self.interaction_model.find_conflicts(names_to_check, rules=rules)
        unknown_medicines = self.interaction_model.unknown_names(
            names_to_check, rules=rules
        )
        allergy_alerts = self.interaction_model.find_allergy_alerts(
            entered_names or active_names, known_allergies
        )

        payload = {
            "checked_medicine": medicine,
            "checked_medicine_b": medicine_b,
            "active_prescriptions": [
                {
                    "id": row["id"],
                    "medicine_name": row["medicine_name"],
                    "dosage": row["dosage"],
                    "prescribed_date": (
                        str(row["prescribed_date"])
                        if row.get("prescribed_date")
                        else ""
                    ),
                }
                for row in prescriptions
            ],
            "conflicts": conflicts,
            "has_conflicts": bool(conflicts or allergy_alerts),
            "allergy_alerts": allergy_alerts,
            "known_allergies": known_allergies,
            "unknown_medicines": unknown_medicines,
            "advisory": CONSULT_ADVISORY,
        }
        if unknown_medicines:
            joined = ", ".join(unknown_medicines)
            payload["message"] = (
                f"No interaction data is available for {joined}, so we cannot "
                "assess these medicines. Please consult a pharmacist or doctor."
            )
        return jsonify(payload)

    def api_override(self):
        if not self.is_logged_in():
            return jsonify({"error": "Please log in to record an override."}), 401
        if not self._can_override():
            return jsonify(
                {"error": "Only an authorized practitioner can override a conflict."}
            ), 403

        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            data = {}

        parsed, error = self._parse_medicine_inputs(data)
        if error:
            return error
        medicine, medicine_b, medicines = parsed

        justification = str(data.get("justification", "")).strip()
        if not justification:
            return jsonify(
                {"error": "Document a clinical justification before overriding."}
            ), 400
        if len(justification) > MAX_JUSTIFICATION:
            return jsonify(
                {
                    "error": f"Justification must be {MAX_JUSTIFICATION} "
                    "characters or fewer."
                }
            ), 400

        user_id = self.get_current_user_id()
        prescriptions = self.prescription_model.active_for_user(user_id)
        active_names = [row["medicine_name"] for row in prescriptions]
        entered_names = [
            name for name in [medicine, medicine_b, *medicines] if name
        ]
        if not entered_names and not active_names:
            return jsonify(
                {"error": "Enter at least one medicine before recording an override."}
            ), 400

        rules = self.interaction_model.all_rules()
        names_to_check = active_names + entered_names
        conflicts = self.interaction_model.find_conflicts(names_to_check, rules=rules)
        known_allergies = self._known_allergies()
        allergy_alerts = self.interaction_model.find_allergy_alerts(
            entered_names or active_names, known_allergies
        )
        if not conflicts and not allergy_alerts:
            return jsonify(
                {"error": "There is no conflict or allergy alert to override."}
            ), 400

        documented_medicines = entered_names or active_names
        alerts = conflicts + allergy_alerts
        override_id = self.override_model.create(
            user_id,
            user_id,
            self.get_current_role(),
            documented_medicines,
            alerts,
            justification,
        )
        return jsonify({
            "message": "Override recorded with documented clinical justification.",
            "override": {
                "id": override_id,
                "justification": justification,
                "medicines": documented_medicines,
                "alerts": alerts,
            },
        }), 201
