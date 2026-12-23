import logging
from datetime import date
from re import fullmatch

from flask import flash, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash

from app.controllers.base_controller import BaseController
from app.models.user_model import UserModel
from app.models.vault_model import VaultModel

auth_logger = logging.getLogger("medilink.auth")


class ProfileController(BaseController):
    def __init__(self):
        self.user_model = UserModel()
        self.vault_model = VaultModel()

    def profile(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to manage your profile.",
                "error",
                "auth.login",
            )

        user_id = self.get_current_user_id()
        if request.method == "POST":
            profile = self._profile_from_form()
            errors = self._validate(profile)
            if errors:
                for error in errors:
                    flash(error, "error")
                return render_template(
                    "profilemanagement.html",
                    profile=profile,
                    mfa_enabled=False,
                ), 400

            user = UserModel(
                profile["name"],
                profile["email"],
                role="user",
                date_of_birth=profile["date_of_birth"],
                phone=profile["phone"],
                address=profile["address"],
                allergies=profile["allergies"],
            )
            if user.email_exists(exclude_id=user_id):
                flash(
                    "That email address is already associated with an account.",
                    "error",
                )
                return render_template(
                    "profilemanagement.html",
                    profile=profile,
                    mfa_enabled=False,
                ), 400
            user.update_profile(user_id)
            flash("Your profile has been updated.", "success")
            return redirect(url_for("profile.profile"))

        profile = self.user_model.find_by_id(user_id)
        if profile is None:
            return self.flash_and_redirect(
                "Your account could not be found. Please log in again.",
                "error",
                "auth.login",
            )

        return self._render_stored_profile(profile)

    def _render_stored_profile(self, profile_row, status=200):
        user = UserModel.from_db(profile_row)
        date_of_birth = user.date_of_birth
        if hasattr(date_of_birth, "isoformat"):
            date_of_birth = date_of_birth.isoformat()
        health_profile = (
            self.vault_model.health_profile_for_user(profile_row["id"]) or {}
        )
        allergies = health_profile.get("allergies") or ""
        if allergies.strip().lower() == "none recorded":
            allergies = ""
        allergies = allergies or user.allergies or ""
        return render_template(
            "profilemanagement.html",
            profile={
                "full_name": user.name,
                "email": user.email,
                "date_of_birth": date_of_birth or "",
                "phone": user.phone or "",
                "address": user.address or "",
                "allergies": allergies,
            },
            mfa_enabled=bool(profile_row.get("mfa_enabled")),
        ), status

    def update_mfa(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to manage two-step verification.",
                "error",
                "auth.login",
            )

        user_id = self.get_current_user_id()
        profile_row = self.user_model.find_by_id(user_id)
        if profile_row is None:
            return self.flash_and_redirect(
                "Your account could not be found. Please log in again.",
                "error",
                "auth.login",
            )

        action = (
            request.form.get("mfa_action") or request.form.get("action") or ""
        ).strip().lower()
        if action not in ("enable", "disable"):
            flash(
                "Choose whether to enable or disable two-step verification.",
                "error",
            )
            return self._render_stored_profile(profile_row, status=400)

        current_password = request.form.get("currentPassword", "")
        if not current_password or not check_password_hash(
            profile_row.get("password") or "", current_password
        ):
            auth_logger.warning(
                "MFA settings blocked reason=bad_password user_id=%s ip=%s",
                user_id,
                request.remote_addr,
            )
            flash("Incorrect current password.", "error")
            return self._render_stored_profile(profile_row, status=400)

        enable = action == "enable"
        self.user_model.set_mfa_enabled(user_id, enable)
        auth_logger.info(
            "MFA settings updated user_id=%s enabled=%s ip=%s",
            user_id,
            enable,
            request.remote_addr,
        )
        if enable:
            flash("Two-step verification enabled.", "success")
        else:
            flash("Two-step verification disabled.", "success")
        return redirect(url_for("profile.profile"))

    def _profile_from_form(self):
        return {
            "name": request.form.get("name", "").strip(),
            "email": request.form.get("email", "").strip().lower(),
            "date_of_birth": request.form.get("dob", "").strip(),
            "phone": request.form.get("phone", "").strip(),
            "address": request.form.get("address", "").strip(),
            "allergies": request.form.get("allergies", "").strip(),
        }

    @staticmethod
    def _validate(profile):
        errors = []
        if not profile["name"]:
            errors.append("Full name is required.")
        elif len(profile["name"]) > 100:
            errors.append("Full name must be 100 characters or fewer.")
        if not profile["email"]:
            errors.append("Email address is required.")
        elif len(profile["email"]) > 100:
            errors.append("Email address must be 100 characters or fewer.")
        elif not fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", profile["email"]):
            errors.append("Enter a valid email address.")
        if not profile["phone"]:
            errors.append("Phone number is required.")
        elif len(profile["phone"]) > 20:
            errors.append("Phone number must be 20 characters or fewer.")
        elif not fullmatch(r"\+?[0-9][0-9\s()-]{7,19}", profile["phone"]):
            errors.append("Enter a valid phone number.")
        if len(profile["address"]) > 255:
            errors.append("Address must be 255 characters or fewer.")
        if len(profile["allergies"]) > 500:
            errors.append("Known allergies must be 500 characters or fewer.")

        if profile["date_of_birth"]:
            try:
                parsed_date = date.fromisoformat(profile["date_of_birth"])
                if parsed_date > date.today():
                    errors.append("Date of birth cannot be in the future.")
                else:
                    profile["date_of_birth"] = parsed_date
            except ValueError:
                errors.append("Enter a valid date of birth.")
        else:
            profile["date_of_birth"] = None

        return errors
