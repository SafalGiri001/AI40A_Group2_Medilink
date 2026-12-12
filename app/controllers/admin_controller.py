# app/controllers/admin_controller.py
from datetime import datetime
from flask import render_template
from app.controllers.base_controller import BaseController


class AdminController(BaseController):
    def admin(self):
        if not self.is_logged_in() or self.get_current_role() != "admin":
            return self.flash_and_redirect(
                "Admin access required.", "danger", "auth.login"
            )

        total_users_row = self.query_one(
            "SELECT COUNT(*) AS cnt FROM users", default={"cnt": 0}
        )
        hospitals_row = self.query_one(
            "SELECT COUNT(*) AS cnt FROM hospitals", default={"cnt": 0}
        )
        doctors_row = self.query_one(
            "SELECT COUNT(*) AS cnt FROM doctors", default={"cnt": 0}
        )
        emergency_contacts_row = self.query_one(
            "SELECT COUNT(*) AS cnt FROM emergency_contacts", default={"cnt": 0}
        )
        recent_users = self.query_all(
            "SELECT id, name, role, created_at FROM users ORDER BY id DESC LIMIT 10",
            default=[],
        )

        total_users = total_users_row.get("cnt", 0)
        hospitals = hospitals_row.get("cnt", 0)
        doctors = doctors_row.get("cnt", 0)
        emergency_contacts = emergency_contacts_row.get("cnt", 0)

        stats = {
            "total_users": total_users,
            "hospitals": hospitals,
            "doctors": doctors,
            "medical_reports": 0,
            "active_users": total_users,
            "pending_registrations": 0,
            "emergency_contacts": emergency_contacts,
            "health_records": 0,
        }

        return render_template(
            "adminmanagement.html",
            stats=stats,
            recent_users=recent_users,
            current_year=datetime.now().year,
        )