"""
AuthController inherits every helper from BaseController (inheritance)
and owns a UserModel instance to talk to the users table (composition).
"""

import re
import time

from flask import jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

import config
from app.controllers.base_controller import BaseController
from app.extensions import limiter
from app.models.user_model import UserModel


EMAIL_PATTERN = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
PASSWORD_RESET_KEY = "password_reset"
PASSWORD_RESET_WINDOW = 15 * 60  # seconds allowed after the code is verified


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


    @limiter.limit(config.LOGIN_RATE_LIMIT, methods=["POST"])
    def forgot_password(self):
        """Step 1: take the email address and hand over to the code step."""
        if request.method != "POST":
            return render_template("forgot.html", email="")

        (email,) = self.get_form_data("email")
        email = email.lower()
        if len(email) > 100 or not EMAIL_PATTERN.fullmatch(email):
            return (
                render_template(
                    "forgot.html",
                    email=email,
                    error="Please enter a valid email address.",
                ),
                400,
            )

        # Starting again always discards any earlier verification.
        session[PASSWORD_RESET_KEY] = {"email": email}

        user = self.user_model.find_by("email", email)
        if user:
            self.send_reset_code(user)

        # Same response either way, so this form cannot reveal who has an account.
        return redirect(url_for("auth.reset_code"))

    def send_reset_code(self, user):
        """Step 2 connection point: create and send this user's 6-digit code.

        Not implemented yet, so no code is sent. It belongs to the code step,
        together with the POST handling in reset_code().
        """

    def pending_reset_email(self):
        """Return the email entered in step 1, or None if no reset was started."""
        return session.get(PASSWORD_RESET_KEY, {}).get("email")

    def mark_reset_code_verified(self):
        """Step 2 connection point: call only after the code has been checked.

        Unlocks /reset-password for the email entered in step 1.
        """
        email = self.pending_reset_email()
        if not email:
            return False
        session[PASSWORD_RESET_KEY] = {
            "email": email,
            "verified_at": int(time.time()),
        }
        return True

    def _verified_reset_email(self):
        """Return the email allowed to set a new password right now, or None."""
        reset = session.get(PASSWORD_RESET_KEY, {})
        verified_at = reset.get("verified_at")
        if not verified_at or time.time() - verified_at > PASSWORD_RESET_WINDOW:
            return None
        return reset.get("email")

    def mfa(self):
        return render_template("mfa.html")

    def reset_code(self):
        return render_template("reset-code.html")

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
        if password != confirm_password:
            return "Passwords do not match."
        return None

    def reset_password(self):
        """Step 3: save a new password once the code step has been passed."""
        email = self._verified_reset_email()
        user = self.user_model.find_by("email", email) if email else None
        if not user:
            session.pop(PASSWORD_RESET_KEY, None)
            return self.flash_and_redirect(
                "Please verify your reset code before choosing a new password.",
                "error",
                "auth.forgot_password",
            )

        if request.method != "POST":
            return render_template("reset-password.html")

        password, confirm_password = self.get_form_data("password", "confirmPassword")
        error = self.validate_new_password(password, confirm_password)
        if error:
            return render_template("reset-password.html", error=error), 400

        self.user_model.change_password(user["id"], password)
        session.clear()
        return self.flash_and_redirect(
            "Your password has been reset. Please log in.", "success", "auth.login"
        )
