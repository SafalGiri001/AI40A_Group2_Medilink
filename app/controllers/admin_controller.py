from flask import render_template, session

from app.controllers.base_controller import BaseController
from app.models.doctor_model import DoctorModel
from app.models.emergency_contact_model import EmergencyContactModel
from app.models.facility_model import FacilityModel
from app.models.user_model import UserModel


class AdminController(BaseController):
    def __init__(self):
        pass

    def _guard(self):
        if not self.is_logged_in():
            self.log_unauthorized_access("admin_not_signed_in")
            return self.flash_and_redirect(
                "Please log in first.", "error", "auth.login"
            )
        if self.get_current_role() != "admin":
            self.log_unauthorized_access("admin_role_required")
            return self.flash_and_redirect(
                "You do not have access to that page.", "error", "dashboard.dashboard"
            )
        return None

    def _admin_context(self):
        admin_name = (session.get("user_name") or "Admin").strip() or "Admin"
        initials = "".join(part[0].upper() for part in admin_name.split()[:2])
        return {
            "admin_name": admin_name,
            "admin_initials": initials or "A",
        }

    def admin(self):
        guard = self._guard()
        if guard:
            return guard

        user_model = UserModel()
        facilities = FacilityModel().find_all_facilities()
        stats = {
            "total_users": user_model.count_all(),
            "hospitals": sum(1 for item in facilities if item["type"] == "hospital"),
            "doctors": DoctorModel().count_all(),
            "emergency_contacts": EmergencyContactModel().count_all(),
            "trauma_centers": sum(1 for item in facilities if item["type"] == "trauma"),
            "pharmacies": sum(1 for item in facilities if item["type"] == "pharmacy"),
        }

        recent_users = []
        for user in reversed(user_model.find_all()[-5:]):
            created_at = user.get("created_at")
            if hasattr(created_at, "strftime"):
                created_at = created_at.strftime("%d %b %Y")
            recent_users.append(
                {
                    "name": user.get("name", ""),
                    "email": user.get("email", ""),
                    "role": user.get("role", "user"),
                    "created_at": created_at or "—",
                }
            )

        return render_template(
            "adminmanagement.html",
            stats=stats,
            recent_users=recent_users,
            **self._admin_context(),
        )

    def users(self):
        guard = self._guard()
        if guard:
            return guard

        user_model = UserModel()
        users = []
        for user in reversed(user_model.find_all()):
            created_at = user.get("created_at")
            if hasattr(created_at, "strftime"):
                created_at = created_at.strftime("%d %b %Y")
            users.append(
                {
                    "name": user.get("name", ""),
                    "email": user.get("email", ""),
                    "role": user.get("role", "user"),
                    "created_at": created_at or "—",
                }
            )

        stats = {
            "total_users": user_model.count_all(),
            "admins": sum(1 for user in users if user["role"] == "admin"),
            "regular_users": sum(1 for user in users if user["role"] == "user"),
        }
        return render_template(
            "admin-users.html",
            users=users,
            stats=stats,
            **self._admin_context(),
        )

    def hospitals(self):
        guard = self._guard()
        if guard:
            return guard

        facilities = FacilityModel().find_all_facilities()
        hospitals = [item for item in facilities if item["type"] == "hospital"]
        pharmacies = [item for item in facilities if item["type"] == "pharmacy"]
        trauma = [item for item in facilities if item["type"] == "trauma"]

        doctors = DoctorModel().search("", "")

        stats = {
            "hospitals": len(hospitals),
            "pharmacies": len(pharmacies),
            "trauma_centers": len(trauma),
            "doctors": len(doctors),
        }
        return render_template(
            "admin-hospitals.html",
            hospitals=hospitals,
            pharmacies=pharmacies,
            trauma=trauma,
            doctors=doctors,
            stats=stats,
            **self._admin_context(),
        )

    def emergency(self):
        guard = self._guard()
        if guard:
            return guard

        contacts = EmergencyContactModel().find_all()
        facilities = FacilityModel().find_all_facilities()
        stats = {
            "emergency_contacts": len(contacts),
            "trauma_centers": sum(1 for item in facilities if item["type"] == "trauma"),
            "hospitals": sum(1 for item in facilities if item["type"] == "hospital"),
            "pharmacies": sum(1 for item in facilities if item["type"] == "pharmacy"),
        }
        return render_template(
            "admin-emergency.html",
            contacts=contacts,
            stats=stats,
            **self._admin_context(),
        )
