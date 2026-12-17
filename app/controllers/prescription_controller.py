from flask import jsonify, render_template, request

from app.controllers.base_controller import BaseController
from app.models.drug_interaction_model import DrugInteractionModel
from app.models.prescription_model import PrescriptionModel

CONSULT_ADVISORY = (
    "Always consult a healthcare professional (doctor or pharmacist) before "
    "starting, stopping, or combining medicines."
)


class PrescriptionController(BaseController):
    def __init__(self):
        self.prescription_model = PrescriptionModel()
        self.interaction_model = DrugInteractionModel()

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
            advisory=CONSULT_ADVISORY,
        )

    def api_check(self):
        if not self.is_logged_in():
            return jsonify({"error": "Please log in to check prescriptions."}), 401

        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            data = {}

        medicine = str(data.get("medicine", "")).strip()
        if len(medicine) > 150:
            return jsonify(
                {"error": "Medicine name must be 150 characters or fewer."}
            ), 400

        prescriptions = self.prescription_model.active_for_user(
            self.get_current_user_id()
        )
        active_names = [row["medicine_name"] for row in prescriptions]
        names_to_check = active_names + ([medicine] if medicine else [])

        if not medicine and not active_names:
            return jsonify({
                "checked_medicine": "",
                "active_prescriptions": [],
                "conflicts": [],
                "has_conflicts": False,
                "advisory": CONSULT_ADVISORY,
                "message": "No active prescriptions are recorded for your account yet.",
            })

        conflicts = self.interaction_model.find_conflicts(names_to_check)
        return jsonify({
            "checked_medicine": medicine,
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
            "has_conflicts": bool(conflicts),
            "advisory": CONSULT_ADVISORY,
        })
