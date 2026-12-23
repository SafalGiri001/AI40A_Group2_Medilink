"""
AuthController inherits every helper from BaseController (inheritance)
and owns a UserModel instance to talk to the users table (composition).
"""

import logging
import re
import secrets
import time

from flask import jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import config
from app.controllers.base_controller import BaseController
from app.extensions import limiter
from app.models.password_reset_model import PasswordResetModel
from app.models.user_model import UserModel
from app.utils import mailer

logger = logging.getLogger(__name__)


def _is_terms_accepted(value):
    """Only real booleans or explicit true-like strings count as acceptance."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value == 1
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes", "on")
    return False


class AuthController(BaseController):
    def __init__(self):
        self.user_model = UserModel()
        self.reset_model = PasswordResetModel()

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

            session.clear()
            # Remembered logins get a persistent cookie; others last for the browser session.
            session.permanent = bool(request.form.get("remember"))
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_email"] = user["email"]
            session["role"] = user["role"]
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
        terms_accepted = _is_terms_accepted(request.form.get("terms"))

        form_data = {"fullName": full_name, "email": email, "terms": terms_accepted}

        errors = self.validate_registration(
            full_name, email, password, confirm_password
        )
        if not terms_accepted:
            errors["terms"] = "You must agree to the Terms and Privacy Policy."

        if errors:
            return render_template("signup.html", errors=errors, form=form_data), 400

        user = UserModel(full_name, email, password, role="user")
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

        user.save()

        return render_template("signup.html", errors={}, form={}, success=True)

    @limiter.limit(config.SIGNUP_RATE_LIMIT, methods=["POST"])
    def api_register(self):
        data = request.get_json(silent=True) or {}
        if not isinstance(data, dict):
            data = {}

        full_name = str(data.get("fullName", "")).strip()
        email = str(data.get("email", "")).strip().lower()
        password = str(data.get("password", ""))
        confirm_password = str(data.get("confirmPassword", ""))
        terms_accepted = _is_terms_accepted(data.get("terms"))

        errors = self.validate_registration(
            full_name, email, password, confirm_password
        )
        if not terms_accepted:
            errors["terms"] = "You must agree to the Terms and Privacy Policy."

        if errors:
            return jsonify({"errors": errors}), 400

        user = UserModel(full_name, email, password, role="user")
        if user.email_exists():
            return jsonify(
                {"errors": {"email": "An account with this email already exists."}}
            ), 409

        user.save()

        return jsonify(
            {
                "message": "Account created! Please log in.",
                "redirect": url_for("auth.login"),
            }
        ), 201


    def forgot_password(self):
        return render_template("forgot.html")

    def mfa(self):
        return render_template("mfa.html")

    def reset_code(self):
        if not session.get("reset_email"):
            return redirect(url_for("auth.forgot_password"))
        return render_template("reset-code.html")

    def reset_password(self):
        if not self._has_password_reset_grant():
            return redirect(url_for("auth.forgot_password"))
        return render_template("reset-password.html")

    def _has_password_reset_grant(self):
        """True when the visitor recently verified a reset code in this session."""
        user_id = session.get("password_reset_user_id")
        expires = session.get("password_reset_expires", 0)
        if (
            not user_id
            or not isinstance(expires, (int, float))
            or expires < time.time()
        ):
            session.pop("password_reset_user_id", None)
            session.pop("password_reset_expires", None)
            return False
        return True

    def _send_reset_code(self, user):
        """Store a fresh code for the user and email it. Returns an error message or None."""
        code = f"{secrets.randbelow(1_000_000):06d}"
        self.reset_model.issue_code(
            user["id"],
            generate_password_hash(code),
            config.RESET_CODE_TTL_MINUTES,
        )
        body = (
            f"Hi {user['name']},\n\n"
            "Use this code to reset your MediLink password:\n\n"
            f"    {code}\n\n"
            f"The code expires in {config.RESET_CODE_TTL_MINUTES} minutes.\n"
            "If you did not ask to reset your password, you can ignore this email.\n"
        )
        try:
            mailer.send_email(user["email"], "Your MediLink password reset code", body)
        except mailer.MailNotConfigured:
            return (
                "Email is not configured yet. Add the Mailtrap SMTP settings "
                "(SMTP_USER and SMTP_PASSWORD) to your .env file."
            )
        except Exception:
            logger.exception("Could not send password reset email")
            return "Could not send the reset email right now. Please try again later."
        return None

    @limiter.limit(config.FORGOT_PASSWORD_RATE_LIMIT, methods=["POST"])
    def api_forgot_password(self):
        data = request.get_json(silent=True) or {}
        if not isinstance(data, dict):
            data = {}
        email = str(data.get("email", "")).strip().lower()

        if (
            not email
            or len(email) > 100
            or not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email)
        ):
            return jsonify(
                {"errors": {"email": "Please enter a valid email address."}}
            ), 400

        session["reset_email"] = email
        session.pop("password_reset_user_id", None)
        session.pop("password_reset_expires", None)

        user = self.user_model.find_by("email", email)
        if user:
            send_error = self._send_reset_code(user)
            if send_error:
                return jsonify({"errors": {"email": send_error}}), 503

        return jsonify(
            {
                "message": "If an account exists for that email, we've sent a 6-digit code.",
                "redirect": url_for("auth.reset_code"),
            }
        )

    @limiter.limit(config.FORGOT_PASSWORD_RATE_LIMIT, methods=["POST"])
    def api_resend_reset_code(self):
        email = session.get("reset_email")
        if not email:
            return jsonify(
                {
                    "errors": {
                        "email": "Enter your email address on the forgot password page first."
                    },
                    "redirect": url_for("auth.forgot_password"),
                }
            ), 400

        user = self.user_model.find_by("email", email)
        if user:
            send_error = self._send_reset_code(user)
            if send_error:
                return jsonify({"errors": {"email": send_error}}), 503

        return jsonify(
            {"message": "If that email has an account, a new code is on its way."}
        )

    @limiter.limit(config.RESET_CODE_RATE_LIMIT, methods=["POST"])
    def api_verify_reset_code(self):
        data = request.get_json(silent=True) or {}
        if not isinstance(data, dict):
            data = {}
        code = str(data.get("code", "")).strip()
        email = session.get("reset_email")

        if not email:
            return jsonify(
                {
                    "errors": {
                        "code": "Request a new code from the forgot password page."
                    }
                }
            ), 400

        if not re.fullmatch(r"\d{6}", code):
            return jsonify(
                {"errors": {"code": "Enter the 6-digit code from your email."}}
            ), 400

        user = self.user_model.find_by("email", email)
        reset = self.reset_model.find_active(user["id"]) if user else None
        if not reset or reset["attempts"] >= config.RESET_CODE_MAX_ATTEMPTS:
            return jsonify(
                {"errors": {"code": "Invalid or expired code. Request a new code."}}
            ), 400

        if not check_password_hash(reset["code_hash"], code):
            self.reset_model.increment_attempts(reset["id"])
            remaining = config.RESET_CODE_MAX_ATTEMPTS - (reset["attempts"] + 1)
            if remaining <= 0:
                message = "Too many incorrect attempts. Request a new code."
            else:
                message = f"Incorrect code. {remaining} attempt(s) left."
            return jsonify({"errors": {"code": message}}), 400

        self.reset_model.mark_used(reset["id"])
        session["password_reset_user_id"] = user["id"]
        session["password_reset_expires"] = (
            time.time() + config.RESET_CODE_TTL_MINUTES * 60
        )
        return jsonify(
            {
                "message": "Code verified.",
                "redirect": url_for("auth.reset_password"),
            }
        )

    def validate_reset_password(self, password, confirm_password):
        errors = {}
        if (
            len(password) < 8
            or not re.search(r"[A-Z]", password)
            or not re.search(r"[a-z]", password)
            or not re.search(r"\d", password)
            or not re.search(r"[^A-Za-z0-9]", password)
        ):
            errors["password"] = (
                "Password must be at least 8 characters and include uppercase, "
                "lowercase, a number and a special character."
            )
        if password != confirm_password:
            errors["confirmPassword"] = "Passwords do not match."
        return errors

    @limiter.limit(config.RESET_PASSWORD_RATE_LIMIT, methods=["POST"])
    def api_reset_password(self):
        if not self._has_password_reset_grant():
            return jsonify(
                {
                    "errors": {
                        "password": "Your reset session expired. Request a new code."
                    }
                }
            ), 403

        data = request.get_json(silent=True) or {}
        if not isinstance(data, dict):
            data = {}
        password = str(data.get("password", ""))
        confirm_password = str(data.get("confirmPassword", ""))

        errors = self.validate_reset_password(password, confirm_password)
        if errors:
            return jsonify({"errors": errors}), 400

        user_id = session["password_reset_user_id"]
        self.user_model.update_password(user_id, password)
        self.reset_model.delete_for_user(user_id)
        session.pop("password_reset_user_id", None)
        session.pop("password_reset_expires", None)
        session.pop("reset_email", None)

        return jsonify(
            {
                "message": "Password updated. You can now log in.",
                "redirect": url_for("auth.login"),
            }
        )
