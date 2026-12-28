from re import fullmatch

from flask import flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from app.controllers.base_controller import BaseController
from app.models.doctor_model import DoctorModel
from app.models.emergency_contact_model import EmergencyContactModel
from app.models.facility_model import FacilityModel
from app.models.feedback_model import FeedbackModel
from app.models.user_model import UserModel


class AdminController(BaseController):
    ADMIN_TABS = ("overview", "healthcare", "users", "reviews", "emergency")
    TAB_ALIASES = {
        "hospitals": "healthcare",
        "doctors": "healthcare",
    }
    TAB_ENDPOINTS = {
        "overview": "admin.admin",
        "healthcare": "admin.healthcare",
        "users": "admin.users",
        "reviews": "admin.reviews",
        "emergency": "admin.emergency",
    }
    EMAIL_PATTERN = r"[^@\s]+@[^@\s]+\.[^@\s]+"

    def __init__(self):
        pass

    def _guard(self):
        if not self.is_logged_in():
            self.log_unauthorized_access("admin_not_signed_in")
            return self.flash_and_redirect(
                "Please log in first.", "error", "auth.login"
            )
        if self.get_current_role() != "admin":
            self.log_unauthorized_access("admin_role_required")
            return self.flash_and_redirect(
                "You do not have access to that page.", "error", "dashboard.dashboard"
            )
        account = self._current_account()
        if account is None:
            session.clear()
            self.log_unauthorized_access("admin_account_missing")
            return self.flash_and_redirect(
                "Please log in first.", "error", "auth.login"
            )
        account_role = str(account.get("role") or "user").strip().lower() or "user"
        if account_role != "admin":
            session["role"] = account_role
            self.log_unauthorized_access("admin_role_revoked")
            return self.flash_and_redirect(
                "You do not have access to that page.", "error", "dashboard.dashboard"
            )
        return None

    def _current_account(self):
        if not hasattr(g, "_admin_account"):
            g._admin_account = UserModel().find_by_id(self.get_current_user_id())
        return g._admin_account

    def _admin_context(self):
        admin_name = (session.get("user_name") or "Admin").strip() or "Admin"
        initials = "".join(part[0].upper() for part in admin_name.split()[:2])
        return {
            "admin_name": admin_name,
            "admin_initials": initials or "A",
            "admin_email": (session.get("user_email") or "").strip(),
        }

    def _render_page(self, template_name, active_tab, **context):
        context["active_tab"] = active_tab
        context.update(self._admin_context())
        return render_template(template_name, **context)

    @staticmethod
    def _as_list(value):
        return list(value) if isinstance(value, (list, tuple)) else []

    @staticmethod
    def _safe_count(value, fallback):
        return value if isinstance(value, int) else fallback

    @staticmethod
    def _is_strong_password(value):
        return (
            len(value) >= 8
            and any(char.isupper() for char in value)
            and any(char.islower() for char in value)
            and any(char.isdigit() for char in value)
            and any(not char.isalnum() for char in value)
        )

    def _redirect_to_tab(self, tab):
        guard = self._guard()
        if guard:
            return guard
        params = {}
        edit_key = (request.args.get("edit") or "").strip()
        if edit_key:
            params["edit"] = edit_key
        return redirect(url_for(self.TAB_ENDPOINTS[tab], **params))

    def _build_users(self):
        user_model = UserModel()
        users = []
        for user in reversed(self._as_list(user_model.find_all())):
            created_at = user.get("created_at")
            if hasattr(created_at, "strftime"):
                created_at = created_at.strftime("%d %b %Y")
            users.append(
                {
                    "id": user.get("id", ""),
                    "name": user.get("name", ""),
                    "email": user.get("email", ""),
                    "role": user.get("role", "user"),
                    "created_at": created_at or "—",
                }
            )

        stats = {
            "total_users": self._safe_count(user_model.count_all(), len(users)),
            "admins": sum(1 for user in users if user["role"] == "admin"),
            "regular_users": sum(1 for user in users if user["role"] == "user"),
        }
        return users, stats

    def _build_healthcare(self):
        facility_model = FacilityModel()
        facilities = self._as_list(facility_model.find_all_facilities())
        hospitals = [item for item in facilities if item.get("type") == "hospital"]
        pharmacies = [item for item in facilities if item.get("type") == "pharmacy"]
        trauma = [item for item in facilities if item.get("type") == "trauma"]

        doctor_model = DoctorModel()
        doctors = self._as_list(doctor_model.search("", ""))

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

        return {
            "facilities": facilities,
            "hospitals": hospitals,
            "pharmacies": pharmacies,
            "trauma": trauma,
            "doctors": doctors,
            "doctors_total": self._safe_count(
                doctor_model.count_all(), len(doctors)
            ),
            "hospital_options": hospital_options,
            "editing": editing,
            "editing_doctor": editing_doctor,
            "stats": {
                "hospitals": len(hospitals),
                "pharmacies": len(pharmacies),
                "trauma_centers": len(trauma),
                "doctors": len(doctors),
            },
        }

    def _build_reviews(self):
        reviews = []
        for review in self._as_list(DoctorModel().admin_reviews()):
            item = dict(review)
            item["created_at"] = self._format_timestamp(item.get("created_at"))
            reviews.append(item)

        feedback = []
        for entry in self._as_list(FeedbackModel().find_all()):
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
        return {
            "reviews": reviews,
            "feedback": feedback,
            "feedback_statuses": FeedbackModel.STATUS_LABELS,
            "stats": stats,
        }

    def _build_emergency(self, facilities):
        contact_model = EmergencyContactModel()
        contacts = self._as_list(contact_model.find_all())
        return {
            "contacts": contacts,
            "stats": {
                "emergency_contacts": self._safe_count(
                    contact_model.count_all(), len(contacts)
                ),
                "trauma_centers": sum(
                    1 for item in facilities if item.get("type") == "trauma"
                ),
                "hospitals": sum(
                    1 for item in facilities if item.get("type") == "hospital"
                ),
                "pharmacies": sum(
                    1 for item in facilities if item.get("type") == "pharmacy"
                ),
            },
        }

    @staticmethod
    def _build_overview_chart(stats):
        entries = (
            ("Users", stats["total_users"], "blue"),
            ("Doctors", stats["doctors"], "teal"),
            ("Hospitals", stats["hospitals"], "indigo"),
            ("Trauma Centers", stats["trauma_centers"], "amber"),
            ("Pharmacies", stats["pharmacies"], "emerald"),
            ("Reviews", stats["reviews"], "rose"),
            ("Feedback", stats["feedback"], "violet"),
        )
        max_value = max((value for _, value, _ in entries), default=0)
        return [
            {
                "label": label,
                "value": value,
                "tone": tone,
                "pct": round(value / max_value * 100) if max_value else 0,
            }
            for label, value, tone in entries
        ]

    def admin(self):
        guard = self._guard()
        if guard:
            return guard

        requested_tab = (request.args.get("tab") or "").strip().lower()
        requested_tab = self.TAB_ALIASES.get(requested_tab, requested_tab)
        if requested_tab in self.TAB_ENDPOINTS and requested_tab != "overview":
            return self._redirect_to_tab(requested_tab)

        users, user_stats = self._build_users()
        healthcare = self._build_healthcare()
        review_data = self._build_reviews()
        emergency_data = self._build_emergency(healthcare["facilities"])

        stats = {
            "total_users": user_stats["total_users"],
            "admins": user_stats["admins"],
            "regular_users": user_stats["regular_users"],
            "hospitals": healthcare["stats"]["hospitals"],
            "pharmacies": healthcare["stats"]["pharmacies"],
            "trauma_centers": healthcare["stats"]["trauma_centers"],
            "doctors": healthcare["doctors_total"],
            "doctors_listed": healthcare["stats"]["doctors"],
            "emergency_contacts": emergency_data["stats"]["emergency_contacts"],
            "reviews": review_data["stats"]["reviews"],
            "average_rating": review_data["stats"]["average_rating"],
            "feedback": review_data["stats"]["feedback"],
            "new_feedback": review_data["stats"]["new_feedback"],
        }

        return self._render_page(
            "admin/overview.html",
            "overview",
            users=users,
            recent_users=users[:5],
            stats=stats,
            overview_chart=self._build_overview_chart(stats),
        )

    def healthcare(self):
        guard = self._guard()
        if guard:
            return guard

        healthcare = self._build_healthcare()
        stats = {
            "hospitals": healthcare["stats"]["hospitals"],
            "pharmacies": healthcare["stats"]["pharmacies"],
            "trauma_centers": healthcare["stats"]["trauma_centers"],
            "doctors_listed": healthcare["stats"]["doctors"],
            "doctors": healthcare["doctors_total"],
        }
        return self._render_page(
            "admin/healthcare.html",
            "healthcare",
            hospitals=healthcare["hospitals"],
            pharmacies=healthcare["pharmacies"],
            trauma=healthcare["trauma"],
            doctors=healthcare["doctors"],
            hospital_options=healthcare["hospital_options"],
            editing=healthcare["editing"],
            editing_doctor=healthcare["editing_doctor"],
            stats=stats,
        )

    def hospitals(self):
        return self._redirect_to_tab("healthcare")

    def facility_map(self):
        guard = self._guard()
        if guard:
            return guard

        facilities = self._as_list(FacilityModel().find_all_facilities())
        return self._render_page(
            "admin/map.html",
            "map",
            facility_count=len(facilities),
        )

    def users(self):
        guard = self._guard()
        if guard:
            return guard

        users, stats = self._build_users()
        return self._render_page(
            "admin/users.html",
            "users",
            users=users,
            stats=stats,
        )

    def reviews(self):
        guard = self._guard()
        if guard:
            return guard

        review_data = self._build_reviews()
        return self._render_page(
            "admin/reviews.html",
            "reviews",
            reviews=review_data["reviews"],
            feedback=review_data["feedback"],
            feedback_statuses=review_data["feedback_statuses"],
            stats=review_data["stats"],
        )

    def emergency(self):
        guard = self._guard()
        if guard:
            return guard

        facilities = self._as_list(FacilityModel().find_all_facilities())
        emergency_data = self._build_emergency(facilities)
        return self._render_page(
            "admin/emergency.html",
            "emergency",
            contacts=emergency_data["contacts"],
            stats=emergency_data["stats"],
        )

    def _profile_data(self, account):
        if account is None:
            return {
                "id": self.get_current_user_id(),
                "name": session.get("user_name") or "Admin",
                "email": session.get("user_email") or "",
                "role": "admin",
                "created_at": "—",
            }
        created_at = account.get("created_at")
        if hasattr(created_at, "strftime"):
            created_at = created_at.strftime("%d %b %Y")
        return {
            "id": account.get("id"),
            "name": account.get("name") or "",
            "email": account.get("email") or "",
            "role": account.get("role") or "admin",
            "created_at": created_at or "—",
        }

    def profile(self):
        guard = self._guard()
        if guard:
            return guard

        user_id = self.get_current_user_id()
        account = self._current_account()
        if request.method == "POST":
            return self._update_profile(user_id, account)

        if account is None:
            flash("Your account could not be found. Please sign in again.", "error")
            return redirect(url_for("auth.login"))
        return self._render_page(
            "admin/profile.html",
            "profile",
            profile=self._profile_data(account),
        )

    def _update_profile(self, user_id, account):
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        errors = []
        if not name:
            errors.append("Full name is required.")
        elif len(name) > 100:
            errors.append("Full name must be 100 characters or fewer.")
        if not email:
            errors.append("Email address is required.")
        elif len(email) > 100:
            errors.append("Email address must be 100 characters or fewer.")
        elif not fullmatch(self.EMAIL_PATTERN, email):
            errors.append("Enter a valid email address.")

        user_model = UserModel()
        if not errors:
            user_model.email = email
            if user_model.email_exists(exclude_id=user_id):
                errors.append(
                    "That email address is already associated with an account."
                )

        if errors:
            for error in errors:
                flash(error, "error")
            profile = self._profile_data(account)
            profile["name"] = name or profile["name"]
            profile["email"] = email or profile["email"]
            return (
                self._render_page(
                    "admin/profile.html",
                    "profile",
                    profile=profile,
                ),
                400,
            )

        user_model.update_account(user_id, name, email)
        session["user_name"] = name
        session["user_email"] = email
        flash("Profile details saved.", "success")
        return redirect(url_for("admin.profile"))

    def change_password(self):
        guard = self._guard()
        if guard:
            return guard

        user_id = self.get_current_user_id()
        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        account = UserModel().find_by_id(user_id)
        password_hash = (account or {}).get("password") or ""
        errors = []
        if not check_password_hash(password_hash, current_password):
            errors.append("Current password is incorrect.")
        if not self._is_strong_password(new_password):
            errors.append(
                "New password must be at least 8 characters and include "
                "uppercase, lowercase, a number and a special character."
            )
        if new_password != confirm_password:
            errors.append("New passwords do not match.")

        if errors:
            for error in errors:
                flash(error, "error")
            return redirect(url_for("admin.profile"))

        UserModel().update_password(user_id, new_password)
        flash("Password updated.", "success")
        return redirect(url_for("admin.profile"))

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
        return redirect(url_for("admin.healthcare"))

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
        return redirect(url_for("admin.healthcare"))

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
        return redirect(url_for("admin.healthcare"))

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
        return redirect(url_for("admin.healthcare"))

    @staticmethod
    def _format_timestamp(value):
        if not value:
            return "—"
        if hasattr(value, "strftime"):
            return value.strftime("%d %b %Y, %H:%M")
        return str(value)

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
