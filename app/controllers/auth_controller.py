"""
AuthController inherits every helper from BaseController (inheritance)
and owns a UserModel instance to talk to the users table (composition).
"""

import re

import pymysql
from flask import (
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

import config
from app.controllers.base_controller import BaseController
from app.extensions import limiter
from app.models.email_verification_model import (
    EmailVerificationModel,
    PasswordResetModel,
)
from app.models.user_model import UserModel
from app.utils.mailer import Mailer


class AuthController(BaseController):
    PENDING_USER_KEY = "pending_verify_user_id"
    PENDING_EMAIL_KEY = "pending_verify_email"
    RESET_USER_KEY = "password_reset_user_id"
    RESET_EMAIL_KEY = "password_reset_email"
    RESET_VERIFIED_KEY = "password_reset_verified_user_id"
    VERIFY_ERROR_MESSAGES = {
        "missing": "That code is no longer valid. Request a new code.",
        "locked": "Too many wrong attempts. Request a new code.",
        "expired": "That code has expired. Request a new code.",
        "invalid": "Incorrect code. Check your email and try again.",
    }

    def __init__(self):
        self.user_model = UserModel()

    def _remember_pending_verification(self, user_id, email):
        session[self.PENDING_USER_KEY] = user_id
        session[self.PENDING_EMAIL_KEY] = email

    def _clear_pending_verification(self):
        session.pop(self.PENDING_USER_KEY, None)
        session.pop(self.PENDING_EMAIL_KEY, None)

    def _send_verification_code(self, user_id, full_name, email):
        """Issue a fresh code and send it. Raises when delivery fails."""
        verification = EmailVerificationModel()
        code = verification.issue_code(user_id)
        Mailer.send_verification_code(email, full_name, code)

    def _start_password_reset(self, user_id, email):
        session[self.RESET_USER_KEY] = user_id
        session[self.RESET_EMAIL_KEY] = email
        session.pop(self.RESET_VERIFIED_KEY, None)

    def _clear_password_reset(self):
        for key in (
            self.RESET_USER_KEY,
            self.RESET_EMAIL_KEY,
            self.RESET_VERIFIED_KEY,
        ):
            session.pop(key, None)

    def _send_password_reset_code(self, user_id, full_name, email):
        """Issue a password reset code and send it. Raises when delivery fails."""
        code = PasswordResetModel().issue_code(user_id)
        Mailer.send_password_reset_code(email, full_name, code)

    @staticmethod
    def _is_terms_accepted(value):
        """Only real booleans or explicit true-like strings count as acceptance."""
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return value == 1
        if isinstance(value, str):
            return value.strip().lower() in ("true", "1", "yes", "on")
        return False

    @limiter.limit(config.LOGIN_RATE_LIMIT, methods=["POST"])
    def login(self):
        if request.method == "POST":
            email, password = self.get_form_data("email", "password")
            email = email.lower()

            if not email or not password:
                return self.flash_and_redirect(
                    "Enter your email and password.", "error", "auth.login"
                )

            user = self.user_model.find_by("email", email)
            if not user or not check_password_hash(user["password"], password):
                return self.flash_and_redirect(
                    "Wrong email or password.", "error", "auth.login"
                )

            if not user.get("email_verified", 1):
                self._remember_pending_verification(user["id"], user["email"])
                return self.flash_and_redirect(
                    "Please verify your email first. Enter the code we emailed you "
                    "or request a new one.",
                    "error",
                    "auth.verify_email",
                )

            session.clear()
            # Remembered logins get a persistent cookie; others last for the browser session.
            session.permanent = bool(request.form.get("remember"))
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_email"] = user["email"]
            session["role"] = user["role"]
            session["user_photo"] = user.get("profile_photo") or ""
            if user["role"] == "admin":
                return redirect(url_for("admin.admin"))
            return redirect(url_for("dashboard.dashboard"))

        return render_template("login-page.html")

    def logout(self):
        session.clear()
        return redirect(url_for("auth.login"))

    def validate_registration(self, full_name, email, password, confirm_password):
        """Return field -> message for an invalid registration (empty when valid)."""
        errors = {}

        if len(full_name) > 100:
            errors["fullName"] = "Full name must be 100 characters or fewer."
        elif len(full_name) < 2:
            errors["fullName"] = "Full name is required."

        if not email or not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email):
            errors["email"] = "Please enter a valid email address."
        elif len(email) > 100:
            errors["email"] = "Email address must be 100 characters or fewer."

        if (
            len(password) < 8
            or not re.search(r"[A-Za-z]", password)
            or not re.search(r"\d", password)
        ):
            errors["password"] = (
                "Password must be at least 8 characters and include a letter and a number."
            )

        if password != confirm_password:
            errors["confirmPassword"] = "Passwords do not match."

        return errors

    @limiter.limit(config.SIGNUP_RATE_LIMIT, methods=["POST"])
    def signup(self):
        if request.method != "POST":
            return render_template("signup.html", errors={}, form={})

        full_name, email, password, confirm_password = self.get_form_data(
            "fullName", "email", "password", "confirmPassword"
        )
        email = email.lower()
        terms_accepted = AuthController._is_terms_accepted(request.form.get("terms"))

        form_data = {"fullName": full_name, "email": email, "terms": terms_accepted}

        errors = self.validate_registration(
            full_name, email, password, confirm_password
        )
        if not terms_accepted:
            errors["terms"] = "You must agree to the Terms and Privacy Policy."

        if errors:
            return render_template("signup.html", errors=errors, form=form_data), 400

        user = UserModel(full_name, email, password, role="user", email_verified=False)
        if user.email_exists():
            return (
                render_template(
                    "signup.html",
                    errors={},
                    form=form_data,
                    duplicate="An account with this email already exists.",
                ),
                409,
            )

        try:
            user_id = user.save()
        except pymysql.err.IntegrityError:
            return (
                render_template(
                    "signup.html",
                    errors={},
                    form=form_data,
                    duplicate="An account with this email already exists.",
                ),
                409,
            )

        try:
            self._send_verification_code(user_id, full_name, email)
        except Exception:
            current_app.logger.exception(
                "Could not send verification email to %s", email
            )
            user.delete_unverified_account(user_id)
            return (
                render_template(
                    "signup.html",
                    errors={
                        "email": "We couldn't send the verification email. Please try again."
                    },
                    form=form_data,
                ),
                502,
            )

        self._remember_pending_verification(user_id, email)
        flash(f"We sent a 6-digit verification code to {email}.", "success")
        return redirect(url_for("auth.verify_email"))

    @limiter.limit(config.SIGNUP_RATE_LIMIT, methods=["POST"])
    def api_register(self):
        data = request.get_json(silent=True) or {}
        if not isinstance(data, dict):
            data = {}

        raw_fields = {
            "fullName": data.get("fullName", ""),
            "email": data.get("email", ""),
            "password": data.get("password", ""),
            "confirmPassword": data.get("confirmPassword", ""),
        }
        field_errors = {}
        for field in raw_fields:
            value = raw_fields[field]
            if value is None:
                raw_fields[field] = ""
            elif not isinstance(value, str):
                field_errors[field] = "Please enter text for this field."
        if field_errors:
            return jsonify({"errors": field_errors}), 400

        full_name = raw_fields["fullName"].strip()
        email = raw_fields["email"].strip().lower()
        password = raw_fields["password"]
        confirm_password = raw_fields["confirmPassword"]
        terms_accepted = AuthController._is_terms_accepted(data.get("terms"))

        errors = self.validate_registration(
            full_name, email, password, confirm_password
        )
        if not terms_accepted:
            errors["terms"] = "You must agree to the Terms and Privacy Policy."

        if errors:
            return jsonify({"errors": errors}), 400

        user = UserModel(full_name, email, password, role="user", email_verified=False)
        if user.email_exists():
            return jsonify(
                {"errors": {"email": "An account with this email already exists."}}
            ), 409

        try:
            user_id = user.save()
        except pymysql.err.IntegrityError:
            return jsonify(
                {"errors": {"email": "An account with this email already exists."}}
            ), 409

        try:
            self._send_verification_code(user_id, full_name, email)
        except Exception:
            current_app.logger.exception(
                "Could not send verification email to %s", email
            )
            user.delete_unverified_account(user_id)
            return jsonify(
                {
                    "errors": {
                        "email": "We couldn't send the verification email. Please try again."
                    }
                }
            ), 502

        self._remember_pending_verification(user_id, email)
        return jsonify(
            {
                "message": f"We sent a 6-digit verification code to {email}.",
                "redirect": url_for("auth.verify_email"),
            }
        ), 201

    @limiter.limit(config.VERIFY_RATE_LIMIT, methods=["POST"])
    def verify_email(self):
        user_id = session.get(self.PENDING_USER_KEY)
        email = session.get(self.PENDING_EMAIL_KEY)
        if not user_id or not email:
            return self.flash_and_redirect(
                "Sign up first, then enter the code we email you.",
                "error",
                "auth.signup",
            )

        if request.method != "POST":
            return render_template("verify-email.html", email=email, error="")

        code = request.form.get("code", "").strip()
        if not re.fullmatch(r"\d{6}", code):
            return (
                render_template(
                    "verify-email.html",
                    email=email,
                    error="Enter the 6-digit code from your email.",
                ),
                400,
            )

        status = EmailVerificationModel().verify(user_id, code)
        if status == "ok":
            self._clear_pending_verification()
            return self.flash_and_redirect(
                "Email verified! You can log in now.", "success", "auth.login"
            )

        return (
            render_template(
                "verify-email.html",
                email=email,
                error=self.VERIFY_ERROR_MESSAGES.get(
                    status,
                    "That code could not be verified. Request a new one.",
                ),
            ),
            400,
        )

    @limiter.limit(config.VERIFY_RATE_LIMIT, methods=["POST"])
    def resend_verification(self):
        user_id = session.get(self.PENDING_USER_KEY)
        email = session.get(self.PENDING_EMAIL_KEY)
        if not user_id or not email:
            return self.flash_and_redirect(
                "Sign up first to get a verification code.", "error", "auth.signup"
            )

        user = self.user_model.find_by("id", user_id)
        if not user:
            self._clear_pending_verification()
            return self.flash_and_redirect(
                "We couldn't find that account. Please sign up again.",
                "error",
                "auth.signup",
            )
        if user.get("email_verified", 1):
            self._clear_pending_verification()
            return self.flash_and_redirect(
                "Your email is already verified.", "success", "auth.login"
            )

        try:
            self._send_verification_code(user_id, user.get("name") or "", email)
        except Exception:
            current_app.logger.exception(
                "Could not resend verification email to %s", email
            )
            flash(
                "We couldn't send a new code right now. Please try again shortly.",
                "error",
            )
            return redirect(url_for("auth.verify_email"))

        flash(f"A new verification code was sent to {email}.", "success")
        return redirect(url_for("auth.verify_email"))

    @limiter.limit(config.PASSWORD_RATE_LIMIT, methods=["POST"])
    def forgot_password(self):
        if request.method != "POST":
            return render_template("forgot.html", error="", email="")

        email = request.form.get("email", "").strip().lower()
        if not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email) or len(email) > 100:
            return (
                render_template(
                    "forgot.html",
                    error="Please enter a valid email address.",
                    email=email,
                ),
                400,
            )

        user = self.user_model.find_by("email", email)
        user_id = user["id"] if user else None
        self._start_password_reset(user_id, email)

        if user:
            try:
                self._send_password_reset_code(
                    user_id, user.get("name") or "", email
                )
            except Exception:
                current_app.logger.exception(
                    "Could not send password reset email to %s", email
                )
                self._clear_password_reset()
                flash(
                    "We couldn't send a reset email right now. Please try again shortly.",
                    "error",
                )
                return redirect(url_for("auth.forgot_password"))

        flash(
            f"If an account exists for {email}, we sent a 6-digit reset code.",
            "success",
        )
        return redirect(url_for("auth.reset_code"))

    def mfa(self):
        return render_template("mfa.html")

    @limiter.limit(config.PASSWORD_RATE_LIMIT, methods=["POST"])
    def reset_code(self):
        email = session.get(self.RESET_EMAIL_KEY)
        user_id = session.get(self.RESET_USER_KEY)
        if not email:
            return self.flash_and_redirect(
                "Enter your email to get a password reset code.",
                "error",
                "auth.forgot_password",
            )
        if request.method != "POST":
            return render_template("reset-code.html", email=email, error="")

        code = request.form.get("code", "").strip()
        if not re.fullmatch(r"\d{6}", code):
            return (
                render_template(
                    "reset-code.html",
                    email=email,
                    error="Enter the 6-digit code from your email.",
                ),
                400,
            )

        status = PasswordResetModel().verify(user_id, code) if user_id else "invalid"
        if status == "ok":
            session.pop(self.RESET_USER_KEY, None)
            session.pop(self.RESET_EMAIL_KEY, None)
            session[self.RESET_VERIFIED_KEY] = user_id
            return redirect(url_for("auth.reset_password"))

        return (
            render_template(
                "reset-code.html",
                email=email,
                error=self.VERIFY_ERROR_MESSAGES.get(
                    status,
                    "That code could not be verified. Request a new one.",
                ),
            ),
            400,
        )

    @limiter.limit(config.PASSWORD_RATE_LIMIT, methods=["POST"])
    def resend_reset_code(self):
        email = session.get(self.RESET_EMAIL_KEY)
        if not email:
            return self.flash_and_redirect(
                "Enter your email to get a password reset code.",
                "error",
                "auth.forgot_password",
            )

        user_id = session.get(self.RESET_USER_KEY)
        if user_id:
            user = self.user_model.find_by("id", user_id)
            if user:
                try:
                    self._send_password_reset_code(
                        user_id, user.get("name") or "", email
                    )
                except Exception:
                    current_app.logger.exception(
                        "Could not resend password reset email to %s", email
                    )
                    flash(
                        "We couldn't send a new code right now. Please try again shortly.",
                        "error",
                    )
                    return redirect(url_for("auth.reset_code"))

        flash(
            f"If an account exists for {email}, we sent a new 6-digit reset code.",
            "success",
        )
        return redirect(url_for("auth.reset_code"))

    @limiter.limit(config.PASSWORD_RATE_LIMIT, methods=["POST"])
    def reset_password(self):
        user_id = session.get(self.RESET_VERIFIED_KEY)
        if not user_id:
            return self.flash_and_redirect(
                "Verify your reset code first.", "error", "auth.forgot_password"
            )
        if request.method != "POST":
            return render_template("reset-password.html", error="")

        password = request.form.get("password", "")
        confirm_password = request.form.get("confirmPassword", "")
        error = ""
        if (
            len(password) < 8
            or not re.search(r"[A-Za-z]", password)
            or not re.search(r"\d", password)
        ):
            error = (
                "Password must be at least 8 characters and include a letter and a number."
            )
        elif password != confirm_password:
            error = "Passwords do not match."
        if error:
            return render_template("reset-password.html", error=error), 400

        self.user_model.change_password(user_id, password)
        self._clear_password_reset()
        return self.flash_and_redirect(
            "Password updated! You can log in with your new password.",
            "success",
            "auth.login",
        )
