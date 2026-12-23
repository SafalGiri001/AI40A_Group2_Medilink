"""
AuthController inherits every helper from BaseController (inheritance)
and owns a UserModel instance to talk to the users table (composition).
"""

import logging
import re
import secrets
from datetime import timedelta
from urllib.parse import urlencode

from flask import flash, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

import config
from app.controllers.base_controller import BaseController
from app.extensions import limiter
from app.models.auth_security_model import (
    AuthSecurityModel,
    hash_secret,
    utc_now,
)
from app.models.user_model import UserModel
from app.security import mark_session_active
from app.services.email_service import (
    EmailDeliveryError,
    send_password_reset_email,
)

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
        self.auth_security_model = AuthSecurityModel()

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

        return render_template(
            "login-page.html",
            reset_success=request.args.get("reset") == "success",
        )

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


    def _password_reset_url(self, raw_token):
        base_url = (config.PUBLIC_BASE_URL or request.url_root).rstrip("/")
        query = urlencode({"token": raw_token})
        return f"{base_url}{url_for('auth.reset_password')}?{query}"

    @limiter.limit(config.PASSWORD_RESET_RATE_LIMIT, methods=["POST"])
    def forgot_password(self):
        if request.method != "POST":
            return render_template("forgot.html", email="")

        (email,) = self.get_form_data("email")
        email = email.lower()
        if len(email) > 100 or not re.match(
            r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email
        ):
            return (
                render_template(
                    "forgot.html",
                    email=email,
                    error="Please enter a valid email address.",
                ),
                400,
            )

        user = self.user_model.find_by("email", email)
        if user:
            raw_token = secrets.token_urlsafe(32)
            now = utc_now()
            expires_at = now + timedelta(
                minutes=config.PASSWORD_RESET_EXPIRY_MINUTES
            )
            self.auth_security_model.create_password_reset_token(
                user["id"], hash_secret(raw_token), expires_at, now=now
            )
            try:
                send_password_reset_email(
                    user["email"],
                    self._password_reset_url(raw_token),
                    config.PASSWORD_RESET_EXPIRY_MINUTES,
                )
            except EmailDeliveryError:
                auth_logger.warning(
                    "Password reset email could not be delivered user_id=%s ip=%s",
                    user["id"],
                    request.remote_addr,
                )
            auth_logger.info(
                "Password reset requested user_id=%s ip=%s",
                user["id"],
                request.remote_addr,
            )

        return render_template(
            "forgot.html",
            email=email,
            sent=True,
            message=(
                "If an account exists for that email, we have sent a password "
                f"reset link. The link expires in "
                f"{config.PASSWORD_RESET_EXPIRY_MINUTES} minutes."
            ),
        )

    def validate_new_password(self, password, confirm_password):
        """Return the first problem with a new password, or None when valid."""
        rules = (
            (len(password) >= 8, "at least 8 characters"),
            (re.search(r"[A-Z]", password), "one uppercase letter"),
            (re.search(r"[a-z]", password), "one lowercase letter"),
            (re.search(r"[0-9]", password), "one number"),
            (re.search(r"[^A-Za-z0-9\s]", password), "one special character"),
        )
        for passed, requirement in rules:
            if not passed:
                return f"Password must contain {requirement}."
        if len(password) > 128:
            return "Password must be 128 characters or fewer."
        if password != confirm_password:
            return "Passwords do not match."
        return None

    def _invalid_reset_response(self, error=None):
        return (
            render_template(
                "reset-password.html",
                token="",
                error=error
                or "This password reset link is invalid or has expired. Please request a new one.",
            ),
            400,
        )

    @limiter.limit(config.PASSWORD_RESET_RATE_LIMIT, methods=["POST"])
    def reset_password(self):
        raw_token = (
            request.form.get("token") or request.args.get("token") or ""
        ).strip()

        if request.method != "POST":
            if not raw_token:
                return self._invalid_reset_response()
            token_row = self.auth_security_model.find_valid_password_reset_token(
                hash_secret(raw_token)
            )
            if not token_row:
                return self._invalid_reset_response()
            return render_template(
                "reset-password.html", token=raw_token, error=None
            )

        token_row = (
            self.auth_security_model.find_valid_password_reset_token(
                hash_secret(raw_token)
            )
            if raw_token
            else None
        )
        if not token_row:
            auth_logger.warning(
                "Password reset blocked reason=invalid_or_expired_token ip=%s",
                request.remote_addr,
            )
            return self._invalid_reset_response()

        password, confirm_password = self.get_form_data(
            "password", "confirmPassword"
        )
        error = self.validate_new_password(password, confirm_password)
        if error:
            return (
                render_template(
                    "reset-password.html", token=raw_token, error=error
                ),
                400,
            )

        user = self.user_model.find_by_id(token_row["user_id"])
        if not user:
            return self._invalid_reset_response()

        if check_password_hash(user["password"], password):
            auth_logger.warning(
                "Password reset blocked reason=password_reused user_id=%s ip=%s",
                user["id"],
                request.remote_addr,
            )
            return (
                render_template(
                    "reset-password.html",
                    token=raw_token,
                    error="New password must be different from your current password.",
                ),
                400,
            )

        self.user_model.change_password(user["id"], password)
        self.auth_security_model.consume_password_reset_token(token_row["id"])
        self.auth_security_model.invalidate_password_reset_tokens(user["id"])
        session.clear()
        auth_logger.info(
            "Password reset completed user_id=%s ip=%s",
            user["id"],
            request.remote_addr,
        )
        return redirect(url_for("auth.login", reset="success"))

    def mfa(self):
        return render_template("mfa.html")

    def reset_code(self):
        return redirect(url_for("auth.forgot_password"))
