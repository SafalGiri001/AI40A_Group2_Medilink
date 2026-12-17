from flask import jsonify, render_template, request

from app.controllers.base_controller import BaseController
from app.models.drug_interaction_model import DrugInteractionModel
from app.models.prescription_model import PrescriptionModel
from app.models.user_model import UserModel

CONSULT_ADVISORY = (
    "Always consult a healthcare professional (doctor or pharmacist) before "
    "starting, stopping, or combining medicines."
)
MAX_CHECK_MEDICINES = 20


class PrescriptionController(BaseController):
    def __init__(self):
        self.prescription_model = PrescriptionModel()
        self.interaction_model = DrugInteractionModel()
        self.user_model = UserModel()

    def _known_allergies(self):
        user = self.user_model.find_by_id(self.get_current_user_id()) or {}
        return [
            display
            for display, _ in self.interaction_model.allergy_terms(
                user.get("allergies", "")
            )
        ]

    def checker(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to use the prescription conflict checker.",
                "error",
                "auth.login",
            )

        prescriptions = self.prescription_model.active_for_user(
            self.get_current_user_id()
        )
        return render_template(
            "prescription-checker.html",
            prescriptions=prescriptions,
            known_allergies=self._known_allergies(),
            suggested_medicines=self.interaction_model.suggestion_names(),
            advisory=CONSULT_ADVISORY,
        )

    def api_check(self):
        if not self.is_logged_in():
            return jsonify({"error": "Please log in to check prescriptions."}), 401

        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            data = {}

        medicine = str(data.get("medicine", "")).strip()
        medicine_b = str(data.get("medicine_b", "")).strip()
        if len(medicine) > 150:
            return jsonify(
                {"error": "Medicine name must be 150 characters or fewer."}
            ), 400
        if len(medicine_b) > 150:
            return jsonify(
                {"error": "Second medicine name must be 150 characters or fewer."}
            ), 400

        raw_medicines = data.get("medicines")
        medicines = []
        if raw_medicines is not None:
            if not isinstance(raw_medicines, list):
                return jsonify(
                    {"error": "medicines must be a list of medicine names."}
                ), 400
            if len(raw_medicines) > MAX_CHECK_MEDICINES:
                return jsonify(
                    {
                        "error": f"You can check up to {MAX_CHECK_MEDICINES} "
                        "medicines at once."
                    }
                ), 400
            for item in raw_medicines:
                name = str(item or "").strip()
                if len(name) > 150:
                    return jsonify(
                        {"error": "Medicine name must be 150 characters or fewer."}
                    ), 400
                if name:
                    medicines.append(name)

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
