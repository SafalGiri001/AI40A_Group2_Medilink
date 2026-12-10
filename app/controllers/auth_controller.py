import re
from flask import jsonify,redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash,generate_password_hash

from app.models.user_model import UserModel



class AuthController:
    def __init__(self):
        pass

    def login(self):
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")

            if not email or not password:
                return render_template(
                    "login-page.html", error="Enter your email and password."
                )

            user = UserModel().find_by("email", email)
            if not user or not check_password_hash(user["password"], password):
                return render_template(
                    "login-page.html", error="Wrong email or password."
                )

            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_email"] = user["email"]
            session["user_role"] = user["role"]
            return redirect(url_for("dashboard.dashboard"))

        return render_template("login-page.html")

    def logout(self):
        session.clear()
        return redirect(url_for("auth.login"))

    def signup(self):
        return render_template("signup.html")

    def api_register(self):
        data = request.get_json(silent=True) or {}

        full_name = str(data.get("fullName", "")).strip()
        email = str(data.get("email", "")).strip().lower()
        password = str(data.get("password", ""))
        confirm_password = str(data.get("confirmPassword", ""))

        errors = {}

        if len(full_name) < 2:
            errors["fullName"] = "Full name is required."

        if not email or not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email):
            errors["email"] = "Please enter a valid email address."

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

        if errors:
            return jsonify({"errors": errors}), 400

        user_model = UserModel()
        if user_model.find_by("email", email):
            return jsonify(
                {"errors": {"email": "An account with this email already exists."}}
            ), 409

        password_hash = generate_password_hash(password)
        created_user = user_model.create(
            name=full_name,
            email=email,
            password=password_hash,
            role="user",
        )

        session.clear()
        session["user_id"] = created_user["id"]
        session["user_name"] = created_user["name"]
        session["user_email"] = created_user["email"]
        session["user_role"] = created_user["role"]

        return jsonify(
            {
                "message": "Account created! A confirmation email has been sent to your inbox.",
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
