from flask import flash, redirect, render_template, request, session, url_for

from app.controllers.base_controller import BaseController
from app.models.doctor_model import DoctorModel
from app.models.emergency_contact_model import EmergencyContactModel
from app.models.facility_model import FacilityModel
from app.models.feedback_model import FeedbackModel
from app.models.user_model import UserModel


class AdminController(BaseController):
    def __init__(self):
        pass

    def _guard(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in first.", "error", "auth.login"
            )
        if self.get_current_role() != "admin":
            return self.flash_and_redirect(
                "You do not have access to that page.", "error", "dashboard.dashboard"
            )
        return None

    def _admin_context(self):
        admin_name = (session.get("user_name") or "Admin").strip() or "Admin"
        initials = "".join(part[0].upper() for part in admin_name.split()[:2])
        return {
            "admin_name": admin_name,
            "admin_initials": initials or "A",
        }

    def admin(self):
        guard = self._guard()
        if guard:
            return guard

        user_model = UserModel()
        facilities = FacilityModel().find_all_facilities()
        stats = {
            "total_users": user_model.count_all(),
            "hospitals": sum(1 for item in facilities if item["type"] == "hospital"),
            "doctors": DoctorModel().count_all(),
            "emergency_contacts": EmergencyContactModel().count_all(),
            "trauma_centers": sum(1 for item in facilities if item["type"] == "trauma"),
            "pharmacies": sum(1 for item in facilities if item["type"] == "pharmacy"),
        }

        recent_users = []
        for user in reversed(user_model.find_all()[-5:]):
            created_at = user.get("created_at")
            if hasattr(created_at, "strftime"):
                created_at = created_at.strftime("%d %b %Y")
            recent_users.append(
                {
                    "name": user.get("name", ""),
                    "email": user.get("email", ""),
                    "role": user.get("role", "user"),
                    "created_at": created_at or "—",
                }
            )

        return render_template(
            "adminmanagement.html",
            stats=stats,
            recent_users=recent_users,
            **self._admin_context(),
        )

    def users(self):
        guard = self._guard()
        if guard:
            return guard

        user_model = UserModel()
        users = []
        for user in reversed(user_model.find_all()):
            created_at = user.get("created_at")
            if hasattr(created_at, "strftime"):
                created_at = created_at.strftime("%d %b %Y")
            users.append(
                {
                    "name": user.get("name", ""),
                    "email": user.get("email", ""),
                    "role": user.get("role", "user"),
                    "created_at": created_at or "—",
                }
            )

        stats = {
            "total_users": user_model.count_all(),
            "admins": sum(1 for user in users if user["role"] == "admin"),
            "regular_users": sum(1 for user in users if user["role"] == "user"),
        }
        return render_template(
            "admin-users.html",
            users=users,
            stats=stats,
            **self._admin_context(),
        )

    def hospitals(self):
        guard = self._guard()
        if guard:
            return guard

        facility_model = FacilityModel()
        facilities = facility_model.find_all_facilities()
        hospitals = [item for item in facilities if item["type"] == "hospital"]
        pharmacies = [item for item in facilities if item["type"] == "pharmacy"]
        trauma = [item for item in facilities if item["type"] == "trauma"]

        doctor_model = DoctorModel()
        doctors = doctor_model.search("", "")

        editing = None
        editing_doctor = None
        edit_key = (request.args.get("edit") or "").strip()
        if edit_key:
            if edit_key.startswith("doctor-"):
                editing_doctor = doctor_model.admin_get(edit_key)
                if not editing_doctor:
                    flash("Doctor record not found.", "error")
            else:
                editing = facility_model.admin_get_facility(edit_key)
                if not editing:
                    flash("Facility record not found.", "error")

        hospital_options = []
        for item in hospitals:
            raw_id = str(item.get("id") or "")
            prefix, _, identifier = raw_id.partition("-")
            if prefix == "hospital" and identifier.isdigit():
                hospital_options.append(
                    {"id": int(identifier), "name": item.get("name") or ""}
                )

        stats = {
            "hospitals": len(hospitals),
            "pharmacies": len(pharmacies),
            "trauma_centers": len(trauma),
            "doctors": len(doctors),
        }
        return render_template(
            "admin-hospitals.html",
            hospitals=hospitals,
            pharmacies=pharmacies,
            trauma=trauma,
            doctors=doctors,
            hospital_options=hospital_options,
            editing=editing,
            editing_doctor=editing_doctor,
            stats=stats,
            **self._admin_context(),
        )

    def save_facility(self):
        guard = self._guard()
        if guard:
            return guard

        data = {
            "form_kind": request.form.get("form_kind", ""),
            "record_key": request.form.get("record_key", ""),
            "facility_type": request.form.get("facility_type", "hospital"),
            "name": request.form.get("name", ""),
            "address": request.form.get("address", ""),
            "city": request.form.get("city", ""),
            "phone": request.form.get("phone", ""),
            "specialty": request.form.get("specialty", ""),
            "latitude": request.form.get("latitude", ""),
            "longitude": request.form.get("longitude", ""),
            "hours_badge": request.form.get("hours_badge", ""),
            "er_hours": request.form.get("er_hours", ""),
            "services": request.form.get("services", ""),
            "trauma_level": request.form.get("trauma_level", ""),
            "trauma_capability": request.form.get("trauma_capability", "unverified"),
            "verification_status": request.form.get("verification_status", "unverified"),
            "emergency_available": request.form.get("emergency_available", ""),
            "emergency_24_7": request.form.get("emergency_24_7", ""),
            "source_url": request.form.get("source_url", ""),
            "last_verified": request.form.get("last_verified", ""),
        }
        record_key = data.pop("record_key").strip()
        _, error = FacilityModel().admin_save_facility(record_key, data)
        if error:
            flash(error, "error")
        else:
            flash("Healthcare information saved successfully.", "success")
        return redirect(url_for("admin.hospitals"))

    def delete_facility(self):
        guard = self._guard()
        if guard:
            return guard

        error = FacilityModel().admin_delete_facility(
            request.form.get("record_key", "")
        )
        if error:
            flash(error, "error")
        else:
            flash("Healthcare facility removed.", "success")
        return redirect(url_for("admin.hospitals"))

    def save_doctor(self):
        guard = self._guard()
        if guard:
            return guard

        data = {
            "hospital_id": request.form.get("hospital_id", ""),
            "full_name": request.form.get("full_name", ""),
            "short_name": request.form.get("short_name", ""),
            "specialty": request.form.get("specialty", ""),
            "qualification": request.form.get("qualification", ""),
            "experience_years": request.form.get("experience_years", ""),
            "opd_fee_usd": request.form.get("opd_fee_usd", ""),
            "opd_fee_npr": request.form.get("opd_fee_npr", ""),
            "clinic_hours": request.form.get("clinic_hours", ""),
            "bio": request.form.get("bio", ""),
            "nmc_reg_no": request.form.get("nmc_reg_no", ""),
            "license_no": request.form.get("license_no", ""),
            "languages": request.form.get("languages", ""),
            "available": 1 if request.form.get("available") else 0,
        }
        record_key = request.form.get("record_key", "").strip()
        _, error = DoctorModel().admin_save_doctor(record_key, data)
        if error:
            flash(error, "error")
        else:
            flash("Doctor profile saved successfully.", "success")
        return redirect(url_for("admin.hospitals"))

    def delete_doctor(self):
        guard = self._guard()
        if guard:
            return guard

        error = DoctorModel().admin_delete_doctor(
            request.form.get("record_key", "")
        )
        if error:
            flash(error, "error")
        else:
            flash("Doctor profile removed.", "success")
        return redirect(url_for("admin.hospitals"))

    @staticmethod
    def _format_timestamp(value):
        if not value:
            return "—"
        if hasattr(value, "strftime"):
            return value.strftime("%d %b %Y, %H:%M")
        return str(value)

    def reviews(self):
        guard = self._guard()
        if guard:
            return guard

        reviews = []
        for review in DoctorModel().admin_reviews():
            item = dict(review)
            item["created_at"] = self._format_timestamp(item.get("created_at"))
            reviews.append(item)

        feedback = []
        for entry in FeedbackModel().find_all():
            item = dict(entry)
            item["created_at"] = self._format_timestamp(item.get("created_at"))
            feedback.append(item)

        ratings = [int(item.get("rating") or 0) for item in reviews]
        stats = {
            "reviews": len(reviews),
            "average_rating": round(sum(ratings) / len(ratings), 1)
            if ratings
            else 0,
            "feedback": len(feedback),
            "new_feedback": sum(1 for item in feedback if item["status"] == "new"),
        }
        return render_template(
            "admin-reviews.html",
            reviews=reviews,
            feedback=feedback,
            stats=stats,
            feedback_statuses=FeedbackModel.STATUS_LABELS,
            **self._admin_context(),
        )

    def delete_review(self, review_id):
        guard = self._guard()
        if guard:
            return guard

        _, error = DoctorModel().admin_delete_review(review_id)
        if error:
            flash(error, "error")
        else:
            flash("Review removed. Doctor rating summary updated.", "success")
        return redirect(url_for("admin.reviews"))

    def update_feedback_status(self, feedback_id):
        guard = self._guard()
        if guard:
            return guard

        error = FeedbackModel().update_status(
            feedback_id, request.form.get("status", "")
        )
        if error:
            flash(error, "error")
        else:
            flash("Feedback status updated.", "success")
        return redirect(url_for("admin.reviews"))

    def delete_feedback(self, feedback_id):
        guard = self._guard()
        if guard:
            return guard

        error = FeedbackModel().delete(feedback_id)
        if error:
            flash(error, "error")
        else:
            flash("Feedback entry removed.", "success")
        return redirect(url_for("admin.reviews"))

    def emergency(self):
        guard = self._guard()
        if guard:
            return guard

        contacts = EmergencyContactModel().find_all()
        facilities = FacilityModel().find_all_facilities()
        stats = {
            "emergency_contacts": len(contacts),
            "trauma_centers": sum(1 for item in facilities if item["type"] == "trauma"),
            "hospitals": sum(1 for item in facilities if item["type"] == "hospital"),
            "pharmacies": sum(1 for item in facilities if item["type"] == "pharmacy"),
        }
        return render_template(
            "admin-emergency.html",
            contacts=contacts,
            stats=stats,
            **self._admin_context(),
        )
