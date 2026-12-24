import logging

from flask import Blueprint, flash, jsonify, redirect, request, session, url_for

from app.controllers.doctor_controller import DoctorController
from app.security import enforce_active_session

auth_logger = logging.getLogger("medilink.auth")


class DoctorRoutes:

    def __init__(self):
        self.bp = Blueprint("doctors", __name__)
        self.controller = DoctorController()

    def _require_login(self):
        if session.get("user_id") and enforce_active_session():
            return None

        auth_logger.warning(
            "Unauthorized access blocked reason=doctor_route_not_signed_in method=%s path=%s ip=%s",
            request.method,
            request.path,
            request.remote_addr,
        )
        if request.path.startswith("/api/"):
            return jsonify({"error": "Please log in to access doctor services."}), 401

        flash("Please log in to find a doctor.", "error")
        return redirect(url_for("auth.login"))

    def register(self):
        self.bp.before_request(self._require_login)
        self.bp.add_url_rule("/doctors", "search", self.controller.search)
        self.bp.add_url_rule(
            "/find-hospital", "find_hospital", self.controller.find_hospital
        )
        self.bp.add_url_rule(
            "/doctors/<int:doctor_id>", "doctor_detail", self.controller.doctor_detail
        )
        self.bp.add_url_rule(
            "/api/doctors/search", "api_search", self.controller.api_search
        )
        self.bp.add_url_rule(
            "/api/doctors/<int:doctor_id>", "api_doctor", self.controller.api_doctor
        )
        self.bp.add_url_rule(
            "/api/doctors/<int:doctor_id>/reviews",
            "create_review",
            self.controller.create_review,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/api/doctors/<int:doctor_id>/reviews/<int:review_id>",
            "update_review",
            self.controller.update_review,
            methods=["PUT", "PATCH"],
        )
        self.bp.add_url_rule(
            "/api/doctors/<int:doctor_id>/reviews/<int:review_id>",
            "delete_review",
            self.controller.delete_review,
            methods=["DELETE"],
        )
        self.bp.add_url_rule(
            "/api/appointments",
            "list_appointments",
            self.controller.list_appointments,
            methods=["GET"],
        )
        self.bp.add_url_rule(
            "/api/appointments",
            "create_appointment",
            self.controller.create_appointment,
            methods=["POST"],
        )