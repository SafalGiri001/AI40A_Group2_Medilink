import re
from datetime import date, datetime, timedelta

from flask import current_app, jsonify, render_template, request

from app.controllers.base_controller import BaseController
from app.models.calendar_model import CalendarModel, EVENT_TYPES
from app.models.doctor_model import DoctorModel
from app.models.notification_model import NotificationModel
from app.utils.follow_up_reminders import (
    ALLOWED_SNOOZE_MINUTES,
    CLOSED_REMINDER_STATUSES,
    DEFAULT_FOLLOW_UP_REMINDER,
    DEFAULT_SNOOZE_MINUTES,
    FOLLOW_UP_TYPE,
    event_window,
    format_clock,
    format_local_datetime,
    lead_minutes,
    parse_local_datetime,
    reminder_timing,
)

DEFAULT_CATEGORY = {
    "appointment": "Consultation",
    "reminder": "Medicine",
    "follow_up": "Follow-up",
}
DEFAULT_STATUS = {
    "appointment": "Confirmed",
    "reminder": "Active",
    "follow_up": "Active",
}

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
MAX_SCHEDULED_NOTIFICATION = datetime(2038, 1, 19, 3, 14, 7)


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
        self.notification_model = NotificationModel()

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

    def _custom_event(self, row, now=None):
        event_type = row.get("event_type")
        if event_type not in EVENT_TYPES:
            event_type = "appointment"

        event = {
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
            "snoozed_until": format_local_datetime(row.get("snoozed_until")),
            "dismissed_at": format_local_datetime(row.get("dismissed_at")),
            "notify_at": "",
            "due": False,
            "active": False,
            "is_snoozed": False,
            "snoozed_label": "",
        }

        if event_type == FOLLOW_UP_TYPE:
            event.update(reminder_timing(event, now))

        return event

    def active_follow_ups_for(self, user_id, now=None):
        now = now or datetime.now()
        reminders = []
        for row in self.calendar_model.follow_up_reminders_for_user(user_id) or []:
            event = self._custom_event(row, now)
            if event["date"] and event["active"]:
                reminders.append(event)
        reminders.sort(
            key=lambda event: (
                event["date"],
                event["start"],
                event["title"].lower(),
            )
        )
        return reminders

    def follow_up_summaries_for(self, user_id, now=None):
        reminders = []
        for row in self.calendar_model.follow_up_reminders_for_user(user_id) or []:
            event = self._custom_event(row, now)
            if not event["date"]:
                continue
            try:
                date_label = date.fromisoformat(event["date"]).strftime("%d %b %Y")
            except ValueError:
                date_label = event["date"]
            start_clock = format_clock(event["start"])
            end_clock = format_clock(event["end"]) if event["end"] else ""
            time_label = (
                f"{start_clock} – {end_clock}" if end_clock else start_clock
            )
            reminders.append(
                {
                    "id": event["id"],
                    "record_id": event["record_id"],
                    "type": event["type"],
                    "title": event["title"],
                    "category": event["category"],
                    "date": event["date"],
                    "start": event["start"],
                    "end": event["end"],
                    "provider": event["provider"],
                    "location": event["location"],
                    "reminder": event["reminder"],
                    "notes": event["notes"],
                    "status": event["status"],
                    "editable": event["editable"],
                    "date_label": date_label,
                    "time_label": time_label,
                    "when_iso": f"{event['date']}T{event['start']}",
                    "what": event["title"] or "Follow-up reminder",
                    "where": event["location"] or "Not specified",
                    "how": event["notes"] or "Not specified",
                }
            )
        reminders.sort(
            key=lambda item: (
                item["date"],
                item["start"],
                item["what"].lower(),
            )
        )
        return reminders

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
            return None, (
                "Choose whether this is an appointment, reminder, or follow-up."
            )

        cleaned = {"type": event_type}
        for field, (limit, label) in FIELD_LIMITS.items():
            value = str(data.get(field) or "").strip()
            if len(value) > limit:
                return None, f"{label} must be {limit} characters or fewer."
            cleaned[field] = value

        if event_type == FOLLOW_UP_TYPE:
            if not cleaned["provider"]:
                return None, "Add the doctor's name for this follow-up reminder."
            if not cleaned["reminder"]:
                cleaned["reminder"] = DEFAULT_FOLLOW_UP_REMINDER
            if cleaned["status"].strip().lower() in ("dismissed", "snoozed"):
                cleaned["status"] = "Active"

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

    def _calendar_notifications(self, event, now):
        if event["status"].strip().lower() in CLOSED_REMINDER_STATUSES:
            return []
        if not event["date"]:
            return []

        start_dt, _ = event_window(event["date"], event["start"], event["end"])
        if not start_dt:
            return []

        if event["type"] == FOLLOW_UP_TYPE:
            timing = reminder_timing(event, now)
            notify_at = parse_local_datetime(timing.get("notify_at")) or start_dt
        else:
            notify_at = start_dt - timedelta(
                minutes=lead_minutes(event.get("reminder"))
            )

        date_label = start_dt.strftime("%d %b %Y")
        time_label = format_clock(event["start"])
        title = event["title"] or "Calendar event"
        reminder = {
            "category": "direct",
            "status": "Reminder",
            "message": f"Reminder: {title} is on {date_label} at {time_label}.",
            "link": "/calendar",
            "created_at": None,
        }
        if notify_at <= now:
            return [reminder]

        items = [
            {
                "category": "direct",
                "status": "Scheduled",
                "message": f"{title} is scheduled for {date_label} at {time_label}.",
                "link": "/calendar",
                "created_at": None,
            }
        ]
        if notify_at <= MAX_SCHEDULED_NOTIFICATION:
            items.append({**reminder, "created_at": notify_at})
        return items

    def _sync_event_notifications(self, user_id, row, now=None):
        if not row:
            return
        now = now or datetime.now()
        event = self._custom_event(row, now)
        self.notification_model.replace_calendar_event(
            user_id,
            row.get("id"),
            self._calendar_notifications(event, now),
        )

    def _sync_notifications_safely(self, user_id, row, now=None):
        try:
            self._sync_event_notifications(user_id, row, now)
        except Exception:
            current_app.logger.exception("Could not sync calendar notifications.")

    def _clear_event_notifications(self, user_id, event_id):
        try:
            self.notification_model.replace_calendar_event(user_id, event_id, [])
        except Exception:
            current_app.logger.exception("Could not clear calendar notifications.")

    def index(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to view your calendar.", "error", "auth.login"
            )
        user_id = self.get_current_user_id()
        if request.args.get("view") == "follow-up":
            return render_template(
                "follow_up_reminders.html",
                reminders=self.follow_up_summaries_for(user_id),
            )
        return render_template(
            "calendar.html",
            events=self._events_for(user_id),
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
        self._sync_notifications_safely(user_id, row)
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
        self._sync_notifications_safely(user_id, row)
        return jsonify({"event": self._custom_event(row)})

    def list_active_reminders(self):
        user_id = self.get_current_user_id()
        if not user_id:
            return jsonify({"error": "Please log in to view reminders."}), 401
        now = datetime.now()
        return jsonify(
            {
                "now": format_local_datetime(now),
                "reminders": self.active_follow_ups_for(user_id, now),
            }
        )

    def _follow_up_row(self, event_id, user_id):
        row = self.calendar_model.find_for_user(event_id, user_id)
        if not row or row.get("event_type") != FOLLOW_UP_TYPE:
            return None
        return row

    def snooze_reminder(self, event_id):
        user_id = self.get_current_user_id()
        if not user_id:
            return jsonify({"error": "Please log in to snooze reminders."}), 401

        payload = request.get_json(silent=True) or {}
        raw_minutes = payload.get("minutes", DEFAULT_SNOOZE_MINUTES)
        try:
            minutes = int(raw_minutes)
        except (TypeError, ValueError):
            minutes = None
        if minutes not in ALLOWED_SNOOZE_MINUTES:
            return (
                jsonify(
                    {
                        "error": (
                            "Choose a snooze time of 5, 10, 15, 30, or 60 minutes."
                        )
                    }
                ),
                400,
            )

        row = self._follow_up_row(event_id, user_id)
        if not row:
            return jsonify({"error": "Follow-up reminder not found."}), 404

        now = datetime.now()
        event = self._custom_event(row, now)
        status = str(row.get("status") or "").strip().lower()
        if status in CLOSED_REMINDER_STATUSES or not event["active"]:
            return (
                jsonify({"error": "This follow-up reminder is no longer active."}),
                409,
            )

        current_notify = parse_local_datetime(event.get("notify_at")) or now
        snoozed_until = max(now, current_notify) + timedelta(minutes=minutes)
        updated = self.calendar_model.snooze_event(event_id, user_id, snoozed_until)
        if not updated:
            return jsonify({"error": "Follow-up reminder not found."}), 404
        self._sync_notifications_safely(user_id, updated, now)
        return jsonify({"reminder": self._custom_event(updated, now)})

    def dismiss_reminder(self, event_id):
        user_id = self.get_current_user_id()
        if not user_id:
            return jsonify({"error": "Please log in to dismiss reminders."}), 401

        row = self._follow_up_row(event_id, user_id)
        if not row:
            return jsonify({"error": "Follow-up reminder not found."}), 404

        now = datetime.now()
        updated = self.calendar_model.dismiss_event(event_id, user_id, now)
        if not updated:
            return jsonify({"error": "Follow-up reminder not found."}), 404
        self._sync_notifications_safely(user_id, updated, now)
        return jsonify({"reminder": self._custom_event(updated, now)})

    def delete_event(self, event_id):
        user_id = self.get_current_user_id()
        if not user_id:
            return jsonify({"error": "Please log in to delete calendar events."}), 401

        if not self.calendar_model.delete_event(event_id, user_id):
            return jsonify({"error": "Calendar event not found."}), 404
        self._clear_event_notifications(user_id, event_id)
        return jsonify({"deleted": True})
