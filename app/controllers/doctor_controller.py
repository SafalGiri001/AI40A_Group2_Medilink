from datetime import date
from flask import abort, jsonify, render_template, request, session

from app.controllers import BaseController
from app.models import DoctorModel, REVIEW_ALREADY_EXISTS_ERROR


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
            doctor["next_slot_label"] = _format_slot_date(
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
        profile = self.doctor_model.get_profile(doctor_id)
        if not profile:
            abort(404)

        patient = self._patient() or {"full_name": "Guest Patient", "patient_code": ""}

        return render_template(
            "doctor-profile.html",
            profile=profile,
            patient=patient,
            all_doctors=self.doctor_model.list_summaries(),
        )

    def api_search(self):
        keyword = request.args.get("q", "").strip()
        return jsonify({"doctors": self.doctor_model.search(keyword)})

    def api_doctor(self, doctor_id):
        profile = self.doctor_model.get_profile(doctor_id)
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

    def create_review(self, doctor_id):
        user_id = self.get_current_user_id()
        if not user_id:
            return jsonify({"error": "Please log in to write a review."}), 401

        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "A valid review is required."}), 400

        rating = data.get("rating")
        if isinstance(rating, bool) or not isinstance(rating, int):
            return jsonify({"error": "Please choose a rating from 1 to 5 stars."}), 400

        if not 1 <= rating <= 5:
            return jsonify({"error": "Please choose a rating from 1 to 5 stars."}), 400

        raw_comment = data.get("comment")
        if raw_comment is None:
            comment = ""
        elif isinstance(raw_comment, str):
            comment = raw_comment.strip()
        else:
            return jsonify({"error": "Please write a few words about your experience."}), 400

        if len(comment) < 3:
            return jsonify({"error": "Please write a few words about your experience."}), 400
        if len(comment) > 1000:
            return jsonify({"error": "Review is too long (1000 characters max)."}), 400

        patient = self._patient()
        patient_name = patient["full_name"] if patient else session.get("user_name", "Patient")

        review, error = self.doctor_model.add_review(
            doctor_id, patient_name, rating, comment, user_id=user_id
        )
        if error:
            status = 409 if error == REVIEW_ALREADY_EXISTS_ERROR else 404
            return jsonify({"error": error}), status

        return jsonify({"review": review}), 201


_format_slot_date = DoctorController._format_slot_date
