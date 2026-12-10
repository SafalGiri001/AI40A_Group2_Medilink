# app/controllers/admin_controller.py
from datetime import datetime
from flask import render_template
from app.controllers.base_controller import BaseController


class AdminController(BaseController):
    def __init__(self):
        super().__init__()

    def admin(self):
        total_users_row = self.query_one(
            "SELECT COUNT(*) AS cnt FROM users", default={"cnt": 0}
        )
        hospitals_row = self.query_one(
            "SELECT COUNT(*) AS cnt FROM facilities WHERE type = %s",
            ("hospital",),
            default={"cnt": 0},
        )
        recent_users = self.query_all(
            "SELECT id, name, email, role, created_at FROM users ORDER BY id DESC LIMIT 10",
            default=[],
        )

        total_users = total_users_row.get("cnt", 0)
        hospitals = hospitals_row.get("cnt", 0)

        stats = {
            "total_users": total_users,
            "hospitals": hospitals,
            "doctors": 0,
            "medical_reports": 0,
            "active_users": total_users,
            "pending_registrations": 0,
            "emergency_contacts": 0,
            "health_records": 0,
        }

        return render_template(
            "adminmanagement.html",
            stats=stats,
            recent_users=recent_users,
            current_year=datetime.now().year,
        )