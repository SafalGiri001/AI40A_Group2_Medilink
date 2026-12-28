"""
AuthController inherits every helper from BaseController (inheritance)
and owns a UserModel instance to talk to the users table (composition).
"""

import logging
import re
import secrets
from datetime import timedelta
from urllib.parse import urlencode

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
from app.models.auth_security_model import (
    AuthSecurityModel,
    hash_mfa_code,
    hash_secret,
    utc_now,
)
from app.models.email_verification_model import EmailVerificationModel
from app.models.user_model import UserModel
from app.security import mark_session_active
from app.services.email_service import (
    EmailDeliveryError,
    send_mfa_code_email,
    send_password_reset_email,
)
from app.utils.mailer import Mailer

auth_logger = logging.getLogger("medilink.auth")


class AuthController(BaseController):
    PENDING_USER_KEY = "pending_verify_user_id"
    PENDING_EMAIL_KEY = "pending_verify_email"
    VERIFY_ERROR_MESSAGES = {
        "missing": "That code is no longer valid. Request a new code.",
        "locked": "Too many wrong attempts. Request a new code.",
        "expired": "That code has expired. Request a new code.",
        "invalid": "Incorrect code. Check your email and try again.",
    }

    def __init__(self):
        self.user_model = UserModel()
        self.auth_security_model = AuthSecurityModel()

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

            if not user.get("email_verified", 1):
                self._remember_pending_verification(user["id"], user["email"])
                return self.flash_and_redirect(
                    "Please verify your email first. Enter the code we emailed you "
                    "or request a new one.",
                    "error",
                    "auth.verify_email",
                )

            if user.get("mfa_enabled"):
                return self._begin_mfa_login(user, request.form.get("remember"))

            session.clear()
            # Remembered logins get a persistent cookie; others last for the browser session.
            session.permanent = bool(request.form.get("remember"))
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_email"] = user["email"]
            session["role"] = user["role"]
            session["user_photo"] = user.get("profile_photo") or ""
            mark_session_active()
            auth_logger.info(
                "Login succeeded user_id=%s ip=%s", user["id"], request.remote_addr
            )
            if user["role"] == "admin":
                return redirect(url_for("admin.admin"))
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

        if not self.auth_security_model.consume_password_reset_token(token_row["id"]):
            auth_logger.warning(
                "Password reset blocked reason=invalid_or_expired_token ip=%s",
                request.remote_addr,
            )
            return self._invalid_reset_response()
        self.user_model.change_password(user["id"], password)
        self.auth_security_model.invalidate_password_reset_tokens(user["id"])
        self.auth_security_model.invalidate_mfa_codes(user["id"])
        session.clear()
        auth_logger.info(
            "Password reset completed user_id=%s ip=%s",
            user["id"],
            request.remote_addr,
        )
        return redirect(url_for("auth.login", reset="success"))

    def _begin_mfa_login(self, user, remember):
        session.clear()
        session["pending_mfa_user_id"] = user["id"]
        session["pending_mfa_remember"] = bool(remember)
        if not self._send_mfa_code(user):
            session.clear()
            flash(
                "We could not send your verification code. Please try again later.",
                "error",
            )
            return redirect(url_for("auth.login"))
        auth_logger.info(
            "MFA challenge sent user_id=%s ip=%s", user["id"], request.remote_addr
        )
        return redirect(url_for("auth.mfa"))

    def _send_mfa_code(self, user):
        code = f"{secrets.randbelow(1000000):06d}"
        now = utc_now()
        self.auth_security_model.create_mfa_code(
            user["id"],
            hash_mfa_code(user["id"], code),
            now + timedelta(minutes=config.MFA_CODE_EXPIRY_MINUTES),
            now=now,
        )
        try:
            send_mfa_code_email(
                user["email"], code, config.MFA_CODE_EXPIRY_MINUTES
            )
        except EmailDeliveryError:
            auth_logger.error(
                "MFA code delivery failed user_id=%s ip=%s",
                user["id"],
                request.remote_addr,
            )
            self.auth_security_model.invalidate_mfa_codes(user["id"], now=now)
            return False
        return True

    def _pending_mfa_user(self):
        user_id = session.get("pending_mfa_user_id")
        if not user_id:
            return None
        user = self.user_model.find_by_id(user_id)
        if (
            not user
            or not user.get("mfa_enabled")
            or not user.get("email_verified", 1)
        ):
            return None
        return user

    @staticmethod
    def _mask_email(email):
        if not email or "@" not in email:
            return "your email"
        name, domain = email.split("@", 1)
        hidden = "*" * max(1, len(name) - 1)
        return f"{name[:1]}{hidden}@{domain}"

    def _render_mfa(self, user, error=None, message=None, status=200):
        return (
            render_template(
                "mfa.html",
                masked_email=self._mask_email(user.get("email")),
                error=error,
                message=message,
            ),
            status,
        )

    @limiter.limit(config.MFA_RATE_LIMIT, methods=["POST"])
    def mfa(self):
        user = self._pending_mfa_user()
        if not user:
            auth_logger.warning(
                "MFA verification blocked reason=no_pending_login ip=%s",
                request.remote_addr,
            )
            return self.flash_and_redirect(
                "Please log in to continue.", "error", "auth.login"
            )

        if request.method != "POST":
            return self._render_mfa(user)

        code = request.form.get("code", "").strip()
        if not re.fullmatch(r"\d{6}", code):
            return self._render_mfa(
                user, error="Enter the 6-digit verification code.", status=400
            )

        code_row = self.auth_security_model.find_latest_mfa_code(user["id"])
        now = utc_now()
        if not code_row:
            auth_logger.warning(
                "MFA verification blocked reason=missing_code user_id=%s ip=%s",
                user["id"],
                request.remote_addr,
            )
            return self._render_mfa(
                user,
                error="Your verification code has expired or was already used. Request a new code.",
                status=400,
            )

        if code_row["expires_at"] <= now:
            self.auth_security_model.mark_mfa_code_used(code_row["id"], now=now)
            auth_logger.warning(
                "MFA verification blocked reason=expired_code user_id=%s ip=%s",
                user["id"],
                request.remote_addr,
            )
            return self._render_mfa(
                user,
                error="Your verification code has expired. Request a new code.",
                status=400,
            )

        attempts = int(code_row.get("attempts") or 0)
        if attempts >= config.MFA_MAX_ATTEMPTS:
            self.auth_security_model.mark_mfa_code_used(code_row["id"], now=now)
            auth_logger.warning(
                "MFA verification blocked reason=too_many_attempts user_id=%s ip=%s",
                user["id"],
                request.remote_addr,
            )
            return self._render_mfa(
                user,
                error="Too many incorrect attempts. Request a new code.",
                status=400,
            )

        if not secrets.compare_digest(
            code_row["code_hash"], hash_mfa_code(user["id"], code)
        ):
            self.auth_security_model.increment_mfa_code_attempts(code_row["id"])
            attempts += 1
            if attempts >= config.MFA_MAX_ATTEMPTS:
                self.auth_security_model.mark_mfa_code_used(
                    code_row["id"], now=now
                )
                error = "Too many incorrect attempts. Request a new code."
            else:
                error = "Incorrect verification code. Please try again."
            auth_logger.warning(
                "MFA verification failed reason=invalid_code user_id=%s attempts=%s ip=%s",
                user["id"],
                attempts,
                request.remote_addr,
            )
            return self._render_mfa(user, error=error, status=400)

        remember = bool(session.get("pending_mfa_remember"))
        self.auth_security_model.mark_mfa_code_used(code_row["id"], now=now)
        session.clear()
        session.permanent = remember
        session["user_id"] = user["id"]
        session["user_name"] = user["name"]
        session["user_email"] = user["email"]
        session["role"] = user["role"]
        session["user_photo"] = user.get("profile_photo") or ""
        mark_session_active()
        auth_logger.info(
            "MFA verification succeeded user_id=%s ip=%s",
            user["id"],
            request.remote_addr,
        )
        if user["role"] == "admin":
            return redirect(url_for("admin.admin"))
        return redirect(url_for("dashboard.dashboard"))

    @limiter.limit(config.MFA_RATE_LIMIT, methods=["POST"])
    def resend_mfa_code(self):
        user = self._pending_mfa_user()
        if not user:
            auth_logger.warning(
                "MFA resend blocked reason=no_pending_login ip=%s",
                request.remote_addr,
            )
            return self.flash_and_redirect(
                "Please log in to continue.", "error", "auth.login"
            )

        if not self._send_mfa_code(user):
            return self._render_mfa(
                user,
                error="We could not send a new code. Please try again later.",
                status=503,
            )
        auth_logger.info(
            "MFA code resent user_id=%s ip=%s", user["id"], request.remote_addr
        )
        return self._render_mfa(
            user, message="A new verification code has been sent to your email."
        )

    @limiter.limit(config.PASSWORD_RATE_LIMIT, methods=["POST"])
    def reset_code(self):
        return redirect(url_for("auth.forgot_password"))
