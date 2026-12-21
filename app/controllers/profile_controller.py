from datetime import date
from re import fullmatch, search

from flask import flash, redirect, render_template, request, session, url_for

import config
from app.controllers.base_controller import BaseController
from app.extensions import limiter
from app.models.user_model import UserModel
from app.models.vault_model import VaultModel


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
                ), 400
            user.update_profile(user_id)
            session["user_name"] = profile["name"]
            session["user_email"] = profile["email"]
            flash("Your profile has been updated.", "success")
            return redirect(url_for("profile.profile"))

        profile = self._profile_form_data(user_id)
        if profile is None:
            return self.flash_and_redirect(
                "Your account could not be found. Please log in again.",
                "error",
                "auth.login",
            )

        return render_template(
            "profilemanagement.html",
            profile=profile,
        )

    @limiter.limit(config.PASSWORD_RATE_LIMIT, methods=["POST"])
    def change_password(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to manage your profile.",
                "error",
                "auth.login",
            )

        user_id = self.get_current_user_id()
        current_password = request.form.get("currentPassword", "")
        new_password = request.form.get("newPassword", "")
        confirm_password = request.form.get("confirmPassword", "")

        errors = self._validate_password_change(
            current_password, new_password, confirm_password
        )

        record = self.user_model.find_by_id(user_id)
        if record is None:
            return self.flash_and_redirect(
                "Your account could not be found. Please log in again.",
                "error",
                "auth.login",
            )

        if not errors and not UserModel.from_db(record).check_password(
            current_password
        ):
            errors.append("Current password is incorrect.")

        if errors:
            for error in errors:
                flash(error, "error")
            return render_template(
                "profilemanagement.html",
                profile=self._profile_form_data(user_id),
            ), 400

        self.user_model.change_password(user_id, new_password)
        flash("Your password has been updated.", "success")
        return redirect(url_for("profile.profile"))

    def _profile_form_data(self, user_id):
        profile = self.user_model.find_by_id(user_id)
        if profile is None:
            return None

        user = UserModel.from_db(profile)
        date_of_birth = user.date_of_birth
        if hasattr(date_of_birth, "isoformat"):
            date_of_birth = date_of_birth.isoformat()
        allergies = profile.get("allergies") or ""
        if allergies.strip().lower() == "none recorded":
            allergies = ""
        return {
            "full_name": user.name,
            "email": user.email,
            "date_of_birth": date_of_birth or "",
            "phone": user.phone or "",
            "address": user.address or "",
            "allergies": allergies,
        }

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
    def _validate_password_change(current_password, new_password, confirm_password):
        errors = []
        if not current_password:
            errors.append("Enter your current password.")
        if (
            len(new_password) < 8
            or not search(r"[A-Za-z]", new_password)
            or not search(r"\d", new_password)
        ):
            errors.append(
                "New password must be at least 8 characters and include a letter and a number."
            )
        if new_password != confirm_password:
            errors.append("New passwords do not match.")
        if new_password and new_password == current_password:
            errors.append("New password must be different from your current password.")
        return errors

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
