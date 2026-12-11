from urllib.parse import urlparse

from flask import flash, redirect, render_template, request, session, url_for

from app.models.auth_model import AuthModel


class AuthController:
    def __init__(self):
        pass

    def login(self):
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            user = AuthModel.authenticate(email, password)

            if user is None:
                flash("Invalid email or password.", "error")
                return render_template("login-page.html", email=email), 401

            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_email"] = user["email"]

            next_url = request.form.get("next", "")
            if next_url and urlparse(next_url).netloc == "":
                return redirect(next_url)
            return redirect(url_for("profile.profile"))

        return render_template("login-page.html")

    def logout(self):
        session.clear()
        return redirect(url_for("auth.login"))

    def signup(self):
        return render_template("signup.html")

    def forgot_password(self):
        return render_template("forgot.html")

    def mfa(self):
        return render_template("mfa.html")

    def reset_code(self):
        return render_template("reset-code.html")

    def reset_password(self):
        return render_template("reset-password.html")
