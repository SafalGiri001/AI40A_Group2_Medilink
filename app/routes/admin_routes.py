from flask import Blueprint
from app.controllers.admin_controller import AdminController


class AdminRoutes:

    def __init__(self):
        self.bp = Blueprint("admin", __name__)
        self.controller = AdminController()

    def register(self):
        self.bp.add_url_rule("/admin", "admin", self.controller.admin)
        self.bp.add_url_rule(
            "/admin/healthcare", "healthcare", self.controller.healthcare
        )
        self.bp.add_url_rule("/admin/map", "map", self.controller.facility_map)
        self.bp.add_url_rule("/admin/hospitals", "hospitals", self.controller.hospitals)
        self.bp.add_url_rule(
            "/admin/profile",
            "profile",
            self.controller.profile,
            methods=["GET", "POST"],
        )
        self.bp.add_url_rule(
            "/admin/profile/password",
            "change_password",
            self.controller.change_password,
            methods=["POST"],
        )
        self.bp.add_url_rule("/admin/users", "users", self.controller.users)
        self.bp.add_url_rule("/admin/reviews", "reviews", self.controller.reviews)
        self.bp.add_url_rule(
            "/admin/hospitals/save",
            "save_facility",
            self.controller.save_facility,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/admin/hospitals/delete",
            "delete_facility",
            self.controller.delete_facility,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/admin/doctors/save",
            "save_doctor",
            self.controller.save_doctor,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/admin/doctors/delete",
            "delete_doctor",
            self.controller.delete_doctor,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/admin/reviews/<int:review_id>/delete",
            "delete_review",
            self.controller.delete_review,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/admin/feedback/<int:feedback_id>/status",
            "update_feedback_status",
            self.controller.update_feedback_status,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/admin/feedback/<int:feedback_id>/delete",
            "delete_feedback",
            self.controller.delete_feedback,
            methods=["POST"],
        )
        self.bp.add_url_rule(
            "/admin/emergency", "emergency", self.controller.emergency
        )
