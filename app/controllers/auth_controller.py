from flask import render_template


class AuthController:
    def __init__(self):
        pass

    def login(self):
        return render_template("login-page.html")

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
