"""
AuthController inherits every helper from BaseController (inheritance)
and owns a UserModel instance to talk to the users table (composition).
"""

import logging
import re

from flask import flash, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

import config
from app.controllers.base_controller import BaseController
from app.extensions import limiter
from app.models.user_model import UserModel
from app.security import mark_session_active

auth_logger = logging.getLogger("medilink.auth")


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

    @limiter.limit(config.LOGIN_RATE_LIMIT, methods=["POST"])
    def login(self):
        if request.method == "POST":
            email, password = self.get_form_data("email", "password")
            email = email.lower()

            if not email or not password:
                auth_logger.warning(
                    "Blocked login attempt reason=missing_credentials email=%r ip=%s",
                    email,
                    request.remote_addr,
                )
                return self.flash_and_redirect(
                    "Enter your email and password.", "error", "auth.login"
                )

            user = self.user_model.find_by("email", email)
            if not user:
                auth_logger.warning(
                    "Blocked login attempt reason=unknown_account email=%r ip=%s",
                    email,
                    request.remote_addr,
                )
                return self.flash_and_redirect(
                    "Wrong email or password.", "error", "auth.login"
                )
            if not check_password_hash(user["password"], password):
                auth_logger.warning(
                    "Blocked login attempt reason=bad_password email=%r ip=%s",
                    email,
                    request.remote_addr,
                )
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
            mark_session_active()
            auth_logger.info(
                "Login succeeded user_id=%s ip=%s", user["id"], request.remote_addr
            )
            return redirect(url_for("dashboard.dashboard"))

        return render_template("login-page.html")

    def logout(self):
        timed_out = request.form.get("timeout") == "1"
        user_id = session.get("user_id")
        session.clear()
        if user_id:
            auth_logger.info(
                "Logout user_id=%s timed_out=%s ip=%s",
                user_id,
                timed_out,
                request.remote_addr,
            )
        if timed_out:
            flash("You were logged out after inactivity. Please log in again.", "error")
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
        return render_template("reset-code.html")

    def reset_password(self):
        return render_template("reset-password.html")
