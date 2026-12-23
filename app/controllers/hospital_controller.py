from flask import abort, jsonify, render_template, session

from app.controllers.base_controller import BaseController
from app.models.hospital_model import HospitalModel


class HospitalController(BaseController):
    def __init__(self):
        pass

    @staticmethod
    def _summary(reviews):
        total = len(reviews)
        if not total:
            return 0.0, 0
        average = round(
            sum(int(review.get("rating") or 0) for review in reviews) / total, 1
        )
        return average, total

    @staticmethod
    def _review_error(error):
        errors = {
            "hospital_not_found": ("Hospital not found.", 404),
            "duplicate_review": (
                "You have already reviewed this hospital. You can edit your existing review instead.",
                409,
            ),
            "review_not_found": ("Review not found.", 404),
            "not_owner": ("You can only edit or delete your own review.", 403),
        }
        message, status = errors.get(
            error, ("Could not complete the review request.", 400)
        )
        return jsonify({"error": message}), status

    def hospital_profile(self, hospital_id=None):
        hospital = (
            HospitalModel.get_by_id(hospital_id)
            if hospital_id is not None
            else HospitalModel.get_default()
        )
        if hospital is None:
            abort(404)
        if (hospital.get("facility_type") or "").strip().lower() == "pharmacy":
            abort(404)

        try:
            reviews = HospitalModel.get_reviews(
                hospital["id"], self.get_current_user_id()
            )
        except Exception:
            reviews = []
        own_review = next(
            (review for review in reviews if review.get("is_own")), None
        )
        review_average, review_count = self._summary(reviews)

        return render_template(
            "hospitalprofile.html",
            hospital=hospital,
            departments=hospital["departments"],
            facilities=hospital["facilities"],
            reviews=reviews,
            own_review=own_review,
            review_average=review_average,
            review_count=review_count,
        )

    def trauma_profile(self, trauma_id):
        hospital = HospitalModel.get_trauma_by_id(trauma_id)
        if hospital is None:
            abort(404)

        try:
            reviews = HospitalModel.get_reviews(
                hospital["id"], self.get_current_user_id()
            )
        except Exception:
            reviews = []
        own_review = next(
            (review for review in reviews if review.get("is_own")), None
        )
        review_average, review_count = self._summary(reviews)

        return render_template(
            "hospitalprofile.html",
            hospital=hospital,
            departments=hospital["departments"],
            facilities=hospital["facilities"],
            reviews=reviews,
            own_review=own_review,
            review_average=review_average,
            review_count=review_count,
        )

    def create_review(self, hospital_id):
        user_id = self.get_current_user_id()
        if not user_id:
            return jsonify({"error": "Please log in to write a review."}), 401

        rating, comment, error = self.parse_review_payload()
        if error:
            return jsonify({"error": error}), 400

        patient_name = (
            HospitalModel.get_patient_name(user_id)
            or session.get("user_name")
            or "Patient"
        )

        review, error = HospitalModel.add_review(
            hospital_id, user_id, patient_name, rating, comment
        )
        if error:
            return self._review_error(error)

        return jsonify({"review": review}), 201

    def update_review(self, hospital_id, review_id):
        user_id = self.get_current_user_id()
        if not user_id:
            return jsonify({"error": "Please log in to edit a review."}), 401

        rating, comment, error = self.parse_review_payload()
        if error:
            return jsonify({"error": error}), 400

        review, error = HospitalModel.update_review(
            hospital_id, review_id, user_id, rating, comment
        )
        if error:
            return self._review_error(error)

        return jsonify({"review": review}), 200

    def delete_review(self, hospital_id, review_id):
        user_id = self.get_current_user_id()
        if not user_id:
            return jsonify({"error": "Please log in to delete a review."}), 401

        result, error = HospitalModel.delete_review(
            hospital_id, review_id, user_id
        )
        if error:
            return self._review_error(error)

        return jsonify(result), 200
