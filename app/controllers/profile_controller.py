import logging
from datetime import date
from re import fullmatch, search

from flask import (
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

import config
from app.controllers.base_controller import BaseController
from app.extensions import limiter
from app.models.email_verification_model import EmailVerificationModel
from app.models.user_model import UserModel
from app.models.vault_model import VaultModel
from app.utils import profile_photos
from app.utils.mailer import Mailer
from app.utils.profile_photos import UploadError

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

            upload = request.files.get("profile_photo")
            has_upload = bool(upload and (upload.filename or "").strip())
            photo_data = None
            photo_extension = None
            if has_upload:
                try:
                    photo_data, photo_extension = profile_photos.read_photo(upload)
                except UploadError as exc:
                    errors.append(str(exc))

            remove_photo = request.form.get(
                "remove_photo", ""
            ).strip().lower() in {"1", "true", "on", "yes"}

            if errors:
                for error in errors:
                    flash(error, "error")
                return self._render_profile(
                    profile,
                    400,
                    mfa_enabled=request.form.get("mfa_enabled") == "1",
                )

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
                return self._render_profile(
                    profile,
                    400,
                    mfa_enabled=request.form.get("mfa_enabled") == "1",
                )

            stored_photo = None
            if has_upload:
                stored_photo = profile_photos.save_photo(
                    photo_data, photo_extension
                )

            old_photo = None
            current_email = (session.get("user_email") or "").strip().lower()
            email_changed = bool(current_email) and (
                profile["email"] != current_email
            )
            try:
                if email_changed:
                    user.update_profile(user_id, email_changed=True)
                else:
                    user.update_profile(user_id)
                if stored_photo:
                    old_photo = user.replace_profile_photo(user_id, stored_photo)
                elif remove_photo:
                    old_photo = user.replace_profile_photo(user_id, None)
            except Exception:
                if stored_photo:
                    profile_photos.delete_photo(stored_photo)
                raise

            if stored_photo:
                if old_photo and old_photo != stored_photo:
                    profile_photos.delete_photo(old_photo)
                session["user_photo"] = stored_photo
            elif remove_photo:
                if old_photo:
                    profile_photos.delete_photo(old_photo)
                session.pop("user_photo", None)

            if email_changed:
                session.clear()
                session["pending_verify_user_id"] = user_id
                session["pending_verify_email"] = profile["email"]
                try:
                    code = EmailVerificationModel().issue_code(user_id)
                    Mailer.send_verification_code(
                        profile["email"], profile["name"], code
                    )
                    flash(
                        f"We sent a 6-digit verification code to {profile['email']}. "
                        "Verify it to continue using your account.",
                        "success",
                    )
                except Exception:
                    auth_logger.exception(
                        "Could not send profile email verification to %s",
                        profile["email"],
                    )
                    flash(
                        "Your email was updated, but we could not send a "
                        "verification code. Please request a new code.",
                        "error",
                    )
                return redirect(url_for("auth.verify_email"))

            session["user_name"] = profile["name"]
            session["user_email"] = profile["email"]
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
        photo = user.profile_photo or ""
        if photo:
            session["user_photo"] = photo
        else:
            session.pop("user_photo", None)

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
        return self._render_profile(
            {
                "full_name": user.name,
                "email": user.email,
                "date_of_birth": date_of_birth or "",
                "phone": user.phone or "",
                "address": user.address or "",
                "allergies": allergies,
            },
            status=status,
            mfa_enabled=bool(profile_row.get("mfa_enabled")),
        )

    @limiter.limit(config.PASSWORD_RATE_LIMIT, methods=["POST"])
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
            return self._render_profile(
                self._profile_form_data(record),
                400,
                mfa_enabled=bool(record.get("mfa_enabled")),
            )

        self.user_model.change_password(user_id, new_password)
        flash("Your password has been updated.", "success")
        return redirect(url_for("profile.profile"))

    def _profile_form_data(self, record):
        user = UserModel.from_db(record)
        date_of_birth = user.date_of_birth
        if hasattr(date_of_birth, "isoformat"):
            date_of_birth = date_of_birth.isoformat()
        health_profile = (
            self.vault_model.health_profile_for_user(self.get_current_user_id())
            or {}
        )
        allergies = health_profile.get("allergies") or ""
        if allergies.strip().lower() == "none recorded":
            allergies = ""
        allergies = allergies or user.allergies or ""
        return {
            "full_name": user.name,
            "email": user.email,
            "date_of_birth": date_of_birth or "",
            "phone": user.phone or "",
            "address": user.address or "",
            "allergies": allergies,
        }

    def profile_photo(self):
        if not self.is_logged_in():
            abort(404)

        row = self.user_model.find_by_id(self.get_current_user_id()) or {}
        stored_name = row.get("profile_photo")
        path = profile_photos.photo_path(stored_name)
        if not path:
            abort(404)

        response = send_file(
            path, mimetype=profile_photos.photo_mimetype(stored_name)
        )
        response.headers["Cache-Control"] = "private, max-age=0, no-cache"
        return response

    def _render_profile(self, profile, status=200, mfa_enabled=None):
        context = dict(profile)
        photo = session.get("user_photo")
        context["photo_url"] = (
            url_for("profile.profile_photo", v=photo) if photo else ""
        )
        return (
            render_template(
                "profilemanagement.html",
                profile=context,
                photo_max_mb=config.PROFILE_PHOTO_MAX_UPLOAD_MB,
                mfa_enabled=bool(mfa_enabled),
                today=date.today().isoformat(),
            ),
            status,
        )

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
