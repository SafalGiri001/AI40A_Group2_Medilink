import re
from datetime import date, datetime

from flask import jsonify, render_template, request

from app.controllers.base_controller import BaseController
from app.models.calendar_model import CalendarModel, EVENT_TYPES
from app.models.doctor_model import DoctorModel

DEFAULT_CATEGORY = {"appointment": "Consultation", "reminder": "Medicine"}
DEFAULT_STATUS = {"appointment": "Confirmed", "reminder": "Active"}

FIELD_LIMITS = {
    "title": (80, "Title"),
    "category": (40, "Category"),
    "provider": (80, "Doctor / provider"),
    "location": (120, "Location"),
    "reminder": (40, "Reminder"),
    "notes": (600, "Notes"),
    "status": (30, "Status"),
}

TIME_PATTERN = re.compile(r"^(\d{1,2}):(\d{2})$")


def _iso_date(value):
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)[:10]


def _normalize_time(value):
    match = TIME_PATTERN.match(str(value or "").strip())
    if not match:
        return None
    hours = int(match.group(1))
    minutes = int(match.group(2))
    if hours > 23 or minutes > 59:
        return None
    return f"{hours:02d}:{minutes:02d}"


def _appointment_time(value):
    raw = str(value or "").strip()
    for time_format in ("%I:%M %p", "%I:%M%p", "%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(raw, time_format).strftime("%H:%M")
        except ValueError:
            continue
    return _normalize_time(raw) or "09:00"


class CalendarController(BaseController):
    def __init__(self):
        self.calendar_model = CalendarModel()
        self.doctor_model = DoctorModel()

    def _appointment_event(self, row):
        event_date = _iso_date(row.get("appointment_date"))
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", event_date):
            return None

        consultation_type = str(
            row.get("consultation_type") or "Doctor appointment"
        ).strip()
        doctor_name = str(row.get("doctor_name") or "Doctor").strip()
        specialty = str(row.get("specialty") or "").strip()
        fee_label = str(row.get("fee_label") or "").strip()

        notes = []
        if specialty:
            notes.append(f"Specialty: {specialty}.")
        if fee_label:
            notes.append(f"Consultation fee: {fee_label}.")
        notes.append("Booked through Find a Doctor.")

        category = (
            "Follow-up" if "follow" in consultation_type.lower() else "Consultation"
        )

        return {
            "id": f"appointment-{row.get('id')}",
            "record_id": row.get("id"),
            "type": "appointment",
            "title": f"{consultation_type} with {doctor_name}"[:80],
            "category": category,
            "date": event_date,
            "start": _appointment_time(row.get("appointment_time")),
            "end": "",
            "provider": doctor_name,
            "location": str(row.get("hospital_name") or "").strip(),
            "reminder": "",
            "notes": " ".join(notes)[:600],
            "status": str(row.get("status") or "Confirmed").strip()[:30],
            "source": "appointment",
            "editable": False,
        }

    def _custom_event(self, row):
        event_type = row.get("event_type")
        if event_type not in EVENT_TYPES:
            event_type = "appointment"

        return {
            "id": f"custom-{row.get('id')}",
            "record_id": row.get("id"),
            "type": event_type,
            "title": str(row.get("title") or "").strip()[:80],
            "category": (
                str(row.get("category") or "").strip()[:40]
                or DEFAULT_CATEGORY[event_type]
            ),
            "date": _iso_date(row.get("event_date")),
            "start": _normalize_time(row.get("start_time")) or "09:00",
            "end": _normalize_time(row.get("end_time")) or "",
            "provider": str(row.get("provider") or "").strip()[:80],
            "location": str(row.get("location") or "").strip()[:120],
            "reminder": str(row.get("reminder") or "").strip()[:40],
            "notes": str(row.get("notes") or "").strip()[:600],
            "status": (
                str(row.get("status") or "").strip()[:30]
                or DEFAULT_STATUS[event_type]
            ),
            "source": "custom",
            "editable": True,
        }

    def _events_for(self, user_id):
        events = []

        for row in self.doctor_model.appointments_for(user_id) or []:
            event = self._appointment_event(row)
            if event:
                events.append(event)

        for row in self.calendar_model.events_for_user(user_id) or []:
            event = self._custom_event(row)
            if event["date"]:
                events.append(event)

        events.sort(
            key=lambda event: (
                event["date"],
                event["start"],
                event["title"].lower(),
            )
        )
        return events

    def _clean_event(self, data):
        if not isinstance(data, dict):
            return None, "A valid calendar event is required."

        event_type = str(data.get("type") or "appointment").strip().lower()
        if event_type not in EVENT_TYPES:
            return None, "Choose whether this is an appointment or a reminder."

        cleaned = {"type": event_type}
        for field, (limit, label) in FIELD_LIMITS.items():
            value = str(data.get(field) or "").strip()
            if len(value) > limit:
                return None, f"{label} must be {limit} characters or fewer."
            cleaned[field] = value

        if not cleaned["title"]:
            return None, "Add a title so you can recognise this event."
        if not cleaned["category"]:
            cleaned["category"] = DEFAULT_CATEGORY[event_type]
        if not cleaned["status"]:
            cleaned["status"] = DEFAULT_STATUS[event_type]

        raw_date = str(data.get("date") or "").strip()
        try:
            parsed_date = date.fromisoformat(raw_date)
        except ValueError:
            return None, "Choose a valid date for this event."
        cleaned["date"] = parsed_date.isoformat()

        start = _normalize_time(data.get("start"))
        if not start:
            return None, "Choose a start time for this event."
        cleaned["start"] = start

        raw_end = str(data.get("end") or "").strip()
        if raw_end:
            end = _normalize_time(raw_end)
            if not end:
                return None, "Choose a valid end time or leave it blank."
            if end <= start:
                return None, "End time must be after the start time."
            cleaned["end"] = end
        else:
            cleaned["end"] = ""

        return cleaned, None

    def index(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to view your calendar.", "error", "auth.login"
            )
        return render_template(
            "calendar.html",
            events=self._events_for(self.get_current_user_id()),
        )

    def list_events(self):
        user_id = self.get_current_user_id()
        if not user_id:
            return jsonify({"error": "Please log in to view your calendar."}), 401
        return jsonify({"events": self._events_for(user_id)})

    def create_event(self):
        user_id = self.get_current_user_id()
        if not user_id:
            return jsonify({"error": "Please log in to add calendar events."}), 401

        data, error = self._clean_event(request.get_json(silent=True))
        if error:
            return jsonify({"error": error}), 400

        row = self.calendar_model.create_event(user_id, data)
        if not row:
            return (
                jsonify({"error": "Could not save this event. Please try again."}),
                500,
            )
        return jsonify({"event": self._custom_event(row)}), 201

    def update_event(self, event_id):
        user_id = self.get_current_user_id()
        if not user_id:
            return jsonify({"error": "Please log in to edit calendar events."}), 401

        data, error = self._clean_event(request.get_json(silent=True))
        if error:
            return jsonify({"error": error}), 400

        row = self.calendar_model.update_event(event_id, user_id, data)
        if not row:
            return jsonify({"error": "Calendar event not found."}), 404
        return jsonify({"event": self._custom_event(row)})

    def delete_event(self, event_id):
        user_id = self.get_current_user_id()
        if not user_id:
            return jsonify({"error": "Please log in to delete calendar events."}), 401

        if not self.calendar_model.delete_event(event_id, user_id):
            return jsonify({"error": "Calendar event not found."}), 404
        return jsonify({"deleted": True})
