from datetime import date
from functools import wraps
from re import fullmatch

from flask import flash, redirect, render_template, request, session, url_for
from pymysql.err import IntegrityError

from app.models.profile_model import ProfileModel


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


class ProfileController:
    def __init__(self):
        pass

    @login_required
    def profile(self):
        user_id = session["user_id"]
        if request.method == "POST":
            profile = self._profile_from_form()
            errors = self._validate(profile)
            if errors:
                for error in errors:
                    flash(error, "error")
                return render_template(
                    "profilemanagement.html",
                    profile=profile,
                ), 400

            try:
                ProfileModel.update(
                    user_id,
                    profile["name"],
                    profile["email"],
                    profile["date_of_birth"] or None,
                    profile["phone"],
                    profile["address"] or None,
                )
            except IntegrityError:
                flash("That email address is already associated with an account.", "error")
                return render_template(
                    "profilemanagement.html",
                    profile=profile,
                ), 400

            flash("Your profile has been updated.", "success")
            return redirect(url_for("profile.profile"))

        profile = ProfileModel.get_by_id(user_id)
        if profile is None:
            session.clear()
            flash("Your account could not be found. Please log in again.", "error")
            return redirect(url_for("auth.login"))

        return render_template(
            "profilemanagement.html",
            profile={
                "full_name": profile["name"],
                "email": profile["email"],
                "date_of_birth": profile["date_of_birth"],
                "phone": profile["phone"] or "",
                "address": profile["address"] or "",
            },
        )

    @staticmethod
    def _profile_from_form():
        return {
            "name": request.form.get("name", "").strip(),
            "email": request.form.get("email", "").strip().lower(),
            "date_of_birth": request.form.get("dob", "").strip(),
            "phone": request.form.get("phone", "").strip(),
            "address": request.form.get("address", "").strip(),
        }

    @staticmethod
    def _validate(profile):
        errors = []
        if not profile["name"]:
            errors.append("Full name is required.")
        if not profile["email"]:
            errors.append("Email address is required.")
        elif not fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", profile["email"]):
            errors.append("Enter a valid email address.")
        if not profile["phone"]:
            errors.append("Phone number is required.")
        elif not fullmatch(r"\+?[0-9][0-9\s()-]{7,19}", profile["phone"]):
            errors.append("Enter a valid phone number.")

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
