from datetime import date

from flask import abort, jsonify, render_template, request, session

from app.controllers.base_controller import BaseController
from app.models.doctor_model import DoctorModel


class DoctorController(BaseController):
    def __init__(self):
        self.doctor_model = DoctorModel()

    @staticmethod
    def _format_slot_date(value):
        if not value:
            return ""
        try:
            day = date.fromisoformat(str(value)[:10])
        except ValueError:
            return ""
        return day.strftime("%a, %d %b")

    def _patient(self):
        user_id = self.get_current_user_id()
        if not user_id:
            return None
        return self.doctor_model.get_patient(user_id)

    def search(self):
        keyword = request.args.get("q", "").strip()
        specialty = request.args.get("specialty", "").strip()
        doctors = self.doctor_model.search(keyword, specialty)
        for doctor in doctors:
            doctor["slots_today"] = int(doctor.get("slots_today") or 0)
            doctor["next_slot_label"] = DoctorController._format_slot_date(
                doctor.get("next_slot_date")
            )

        return render_template(
            "doctor-search.html",
            doctors=doctors,
            specialties=self.doctor_model.specialties(),
            keyword=keyword,
            selected_specialty=specialty,
        )

    def find_hospital(self):
        return self.search()

    def doctor_detail(self, doctor_id):
        user_id = self.get_current_user_id()
        profile = self.doctor_model.get_profile(doctor_id, user_id=user_id)
        if not profile:
            abort(404)

        patient = self._patient() or {"full_name": "Guest Patient", "patient_code": ""}
        own_review = next(
            (review for review in profile.get("reviews", []) if review.get("is_own")),
            None,
        )

        return render_template(
            "doctor-profile.html",
            profile=profile,
            patient=patient,
            own_review=own_review,
            all_doctors=self.doctor_model.list_summaries(),
        )

    def api_search(self):
        keyword = request.args.get("q", "").strip()
        return jsonify({"doctors": self.doctor_model.search(keyword)})

    def api_doctor(self, doctor_id):
        profile = self.doctor_model.get_profile(
            doctor_id, user_id=self.get_current_user_id()
        )
        if not profile:
            return jsonify({"error": "Doctor not found."}), 404
        return jsonify(profile)

    def list_appointments(self):
        user_id = self.get_current_user_id()
        if not user_id:
            return jsonify({"error": "Please log in to view appointments."}), 401
        return jsonify({"appointments": self.doctor_model.appointments_for(user_id)})
    
    def create_appointment(self):
        user_id = self.get_current_user_id()
        if not user_id:
            return jsonify({"error": "Please log in to book an appointment."}), 401

        patient = self._patient()
        if not patient:
            return (
                jsonify({"error": "No patient profile is linked to your account."}),
                400,
            )

        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "A valid doctor and time slot are required."}), 400

        doctor_id = data.get("doctor_id")
        slot_id = data.get("slot_id")
        if (
            not isinstance(doctor_id, int)
            or isinstance(doctor_id, bool)
            or not isinstance(slot_id, int)
            or isinstance(slot_id, bool)
        ):
            return jsonify({"error": "A valid doctor and time slot are required."}), 400

        consultation_type = (
            str(data.get("consultation_type") or "In-person OPD").strip()[:60]
            or "In-person OPD"
        )

        appointment, error = self.doctor_model.book_appointment(
            patient["id"], doctor_id, slot_id, consultation_type
        )
        if error:
            return jsonify({"error": error}), 409

        return jsonify({"appointment": appointment}), 201

    @staticmethod
    def _review_error(error):
        errors = {
            "doctor_not_found": ("Doctor not found.", 404),
            "duplicate_review": (
                "You have already reviewed this doctor. You can edit your existing review instead.",
                409,
            ),
            "review_not_found": ("Review not found.", 404),
            "not_owner": ("You can only edit or delete your own review.", 403),
        }
        message, status = errors.get(
            error, ("Could not complete the review request.", 400)
        )
        return jsonify({"error": message}), status

    def create_review(self, doctor_id):
        user_id = self.get_current_user_id()
        if not user_id:
            return jsonify({"error": "Please log in to write a review."}), 401

        rating, comment, error = self.parse_review_payload()
        if error:
            return jsonify({"error": error}), 400

        patient = self._patient()
        patient_name = (
            patient["full_name"] if patient else session.get("user_name", "Patient")
        )

        review, error = self.doctor_model.add_review(
            doctor_id, user_id, patient_name, rating, comment
        )
        if error:
            return self._review_error(error)

        return jsonify({"review": review}), 201

    def update_review(self, doctor_id, review_id):
        user_id = self.get_current_user_id()
        if not user_id:
            return jsonify({"error": "Please log in to edit a review."}), 401

        rating, comment, error = self.parse_review_payload()
        if error:
            return jsonify({"error": error}), 400

        review, error = self.doctor_model.update_review(
            doctor_id, review_id, user_id, rating, comment
        )
        if error:
            return self._review_error(error)

        return jsonify({"review": review}), 200

    def delete_review(self, doctor_id, review_id):
        user_id = self.get_current_user_id()
        if not user_id:
            return jsonify({"error": "Please log in to delete a review."}), 401

        result, error = self.doctor_model.delete_review(
            doctor_id, review_id, user_id
        )
        if error:
            return self._review_error(error)

        return jsonify(result), 200
