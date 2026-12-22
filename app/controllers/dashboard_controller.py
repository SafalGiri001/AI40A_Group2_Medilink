from datetime import date, datetime

from flask import current_app, render_template, session, url_for

from app.controllers import BaseController
from app.models import DoctorModel, PrescriptionModel, VaultModel


class DashboardController(BaseController):
    def __init__(self):
        self.vault_model = VaultModel()
        self.prescription_model = PrescriptionModel()
        self.doctor_model = DoctorModel()

    @staticmethod
    def _parse_date(value):
        if not value:
            return None
        try:
            return date.fromisoformat(str(value)[:10])
        except ValueError:
            return None

    @staticmethod
    def _format_date(value):
        parsed = DashboardController._parse_date(value)
        return parsed.strftime("%d %b %Y") if parsed else (str(value) if value else "")

    @staticmethod
    def _join(parts):
        return " · ".join(
            str(part).strip() for part in parts if part and str(part).strip()
        )

    @staticmethod
    def _parse_time_24h(value):
        raw = str(value or "").strip().lower()
        if not raw:
            return ""
        period = ""
        if raw.endswith("am") or raw.endswith("pm"):
            period = raw[-2:]
            raw = raw[:-2].strip()
        parts = raw.split(":")
        try:
            hour = int(parts[0])
            minute = int(parts[1]) if len(parts) > 1 else 0
        except (TypeError, ValueError):
            return ""
        if not 0 <= minute <= 59:
            return ""
        if period:
            if not 1 <= hour <= 12:
                return ""
            if period == "am":
                hour = 0 if hour == 12 else hour
            else:
                hour = 12 if hour == 12 else hour + 12
        elif not 0 <= hour <= 23:
            return ""
        return f"{hour:02d}:{minute:02d}"

    @staticmethod
    def _next_appointment_iso(appointment):
        day = DashboardController._parse_date(appointment.get("appointment_date"))
        time_24 = DashboardController._parse_time_24h(
            appointment.get("appointment_time")
        )
        if not day or not time_24:
            return ""
        return f"{day.isoformat()}T{time_24}:00"

    def dashboard(self):
        denied = self.require_login("Please log in to view your dashboard.")
        if denied:
            return denied

        user_id = self.get_current_user_id()
        records = self.vault_model.records_for_user(user_id) or []
        prescriptions = self.prescription_model.active_for_user(user_id) or []
        appointments = self.doctor_model.appointments_for(user_id) or []

        today_date = date.today()
        upcoming = []
        for appointment in appointments:
            appointment_day = DashboardController._parse_date(
                appointment.get("appointment_date")
            )
            status = str(appointment.get("status") or "").strip().lower()
            if (
                appointment_day
                and appointment_day >= today_date
                and status not in ("cancelled", "canceled")
            ):
                upcoming.append(appointment)
        upcoming.sort(
            key=lambda item: (
                str(item.get("appointment_date") or ""),
                str(item.get("appointment_time") or ""),
            )
        )

        reminders = []
        for appointment in upcoming[:3]:
            when = DashboardController._format_date(
                appointment.get("appointment_date")
            )
            appointment_time = (appointment.get("appointment_time") or "").strip()
            if appointment_time:
                when = f"{when} at {appointment_time}"
            reminders.append(
                {
                    "pill_class": "pill-blue",
                    "badge": appointment.get("status") or "Confirmed",
                    "title": (
                        f"{appointment.get('consultation_type') or 'Appointment'} "
                        f"with {appointment.get('doctor_name') or 'your doctor'}"
                    ),
                    "meta": DashboardController._join(
                        [when, appointment.get("hospital_name")]
                    ),
                }
            )
        for prescription in prescriptions[:2]:
            medicine = " ".join(
                part
                for part in (
                    prescription.get("medicine_name"),
                    prescription.get("dosage"),
                )
                if part
            )
            reminders.append(
                {
                    "pill_class": "pill-green",
                    "badge": "Medicine",
                    "title": medicine or "Prescription",
                    "meta": DashboardController._join(
                        [
                            prescription.get("frequency"),
                            prescription.get("instructions"),
                            prescription.get("prescribed_by"),
                        ]
                    ),
                }
            )

        activity = []
        for record in records:
            activity.append(
                {
                    "title": record.get("title") or "Medical report",
                    "provider": record.get("facility") or "—",
                    "date": DashboardController._format_date(record.get("record_date")),
                    "sort": str(record.get("record_date") or "")[:10],
                    "category": record.get("record_type") or "Report",
                }
            )
        for prescription in prescriptions:
            medicine = " ".join(
                part
                for part in (
                    prescription.get("medicine_name"),
                    prescription.get("dosage"),
                )
                if part
            )
            activity.append(
                {
                    "title": medicine or "Prescription",
                    "provider": prescription.get("prescribed_by") or "—",
                    "date": DashboardController._format_date(
                        prescription.get("prescribed_date")
                    ),
                    "sort": str(prescription.get("prescribed_date") or "")[:10],
                    "category": "Prescription",
                }
            )
        for appointment in appointments:
            activity.append(
                {
                    "title": (
                        f"{appointment.get('consultation_type') or 'Appointment'} "
                        f"with {appointment.get('doctor_name') or 'Doctor'}"
                    ),
                    "provider": appointment.get("hospital_name") or "—",
                    "date": DashboardController._format_date(
                        appointment.get("appointment_date")
                    ),
                    "sort": str(appointment.get("appointment_date") or "")[:10],
                    "category": "Appointment",
                }
            )
        activity.sort(key=lambda item: item["sort"], reverse=True)

        if upcoming:
            upcoming_meta = (
                f"Next: {DashboardController._format_date(upcoming[0].get('appointment_date'))}"
            )
            next_appointment_at = DashboardController._next_appointment_iso(upcoming[0])
        else:
            upcoming_meta = "No appointments booked"
            next_appointment_at = ""

        if prescriptions:
            active_medicine_meta = (
                f"{len(prescriptions)} active prescription"
                f"{'s' if len(prescriptions) != 1 else ''}"
            )
        else:
            active_medicine_meta = "No active medicines"

        if records:
            saved_reports_meta = (
                f"{len(records)} report{'s' if len(records) != 1 else ''} "
                "stored securely"
            )
        else:
            saved_reports_meta = "Upload your first report"

        user_name = session.get("user_name", "")
        initials = "".join(part[0] for part in user_name.split()[:2]).upper()
        now = datetime.now()
        if now.hour < 12:
            greeting = "Good morning"
        elif now.hour < 17:
            greeting = "Good afternoon"
        else:
            greeting = "Good evening"
        return render_template(
            "dashboard.html",
            vault_url=url_for("vault.vault")
            if "vault.vault" in current_app.view_functions
            else "/vault",
            user_name=user_name,
            initials=initials or "ML",
            greeting=greeting,
            today=now.strftime("%A, %B %d, %Y"),
            today_iso=now.date().isoformat(),
            current_time=now.strftime("%I:%M %p").lstrip("0"),
            next_appointment_at=next_appointment_at,
            recent_reports=[
                {
                    **record,
                    "display_date": DashboardController._format_date(
                        record.get("record_date")
                    ),
                }
                for record in records[:3]
            ],
            active_prescriptions=prescriptions[:3],
            active_medicine_count=len(prescriptions),
            active_medicine_meta=active_medicine_meta,
            upcoming_count=len(upcoming),
            upcoming_meta=upcoming_meta,
            saved_reports_count=len(records),
            saved_reports_meta=saved_reports_meta,
            reminders=reminders,
            activity=activity[:6],
        )
