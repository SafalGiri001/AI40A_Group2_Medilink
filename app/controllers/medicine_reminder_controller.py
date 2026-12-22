import re
from datetime import date, timedelta

from flask import jsonify, render_template, request

from app.controllers.base_controller import BaseController
from app.models.medicine_reminder_model import MedicineReminderModel

MAX_REMINDERS = 30
MAX_MEDICINE_LENGTH = 150
MAX_DOSAGE_LENGTH = 80
MAX_INSTRUCTION_LENGTH = 120
TIME_PATTERN = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
ACTIONS = ("taken", "skipped", "pending")

SAMPLE_REMINDERS = [
    {
        "medicine": "Metformin",
        "dose": "500 mg",
        "time": "08:00",
        "instruction": "After breakfast",
    },
    {
        "medicine": "Amlodipine",
        "dose": "5 mg",
        "time": "09:00",
        "instruction": "After breakfast",
    },
    {
        "medicine": "Metformin",
        "dose": "500 mg",
        "time": "13:30",
        "instruction": "After lunch",
    },
    {
        "medicine": "Atorvastatin",
        "dose": "10 mg",
        "time": "21:00",
        "instruction": "Before bed",
    },
]


def _format_time(value):
    if isinstance(value, timedelta):
        total_seconds = int(value.total_seconds())
        hours = (total_seconds // 3600) % 24
        minutes = (total_seconds % 3600) // 60
        return f"{hours:02d}:{minutes:02d}"
    if hasattr(value, "strftime"):
        return value.strftime("%H:%M")
    text = str(value or "")
    return text[:5] if len(text) >= 5 else text


def _format_date(value):
    if value is None:
        return ""
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)[:10]


def _format_datetime(value):
    if value is None:
        return ""
    if hasattr(value, "isoformat"):
        return value.isoformat(timespec="seconds")
    return str(value).replace(" ", "T")


class MedicineReminderController(BaseController):
    def __init__(self):
        self.reminder_model = MedicineReminderModel()

    def index(self):
        if not self.is_logged_in():
            return self.flash_and_redirect(
                "Please log in to use the medicine reminder.",
                "error",
                "auth.login",
            )

        state = self._state_payload(self.get_current_user_id())
        return render_template(
            "medicine-reminder.html",
            initial_reminders=state["reminders"],
            initial_history=state["history"],
        )

    def api_list(self):
        if not self.is_logged_in():
            return self._login_required()
        return jsonify(self._state_payload(self.get_current_user_id()))

    def api_create(self):
        if not self.is_logged_in():
            return self._login_required()
        user_id = self.get_current_user_id()

        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            data = {}

        medicine = str(data.get("medicine", "")).strip()
        dose = str(data.get("dose", "")).strip()
        time_value = str(data.get("time", "")).strip()
        instruction = str(data.get("instruction", "With food")).strip() or "With food"

        if not medicine or len(medicine) > MAX_MEDICINE_LENGTH:
            return jsonify(
                {"error": "Enter a medicine name up to 150 characters."}
            ), 400
        if not dose or len(dose) > MAX_DOSAGE_LENGTH:
            return jsonify({"error": "Enter a dose up to 80 characters."}), 400
        if not TIME_PATTERN.fullmatch(time_value):
            return jsonify({"error": "Choose a valid reminder time."}), 400
        if len(instruction) > MAX_INSTRUCTION_LENGTH:
            return jsonify(
                {"error": "Instruction must be 120 characters or fewer."}
            ), 400

        if len(self.reminder_model.list_for_user(user_id)) >= MAX_REMINDERS:
            return jsonify(
                {"error": "This demo keeps up to 30 reminders."}
            ), 400

        new_id = self.reminder_model.create(
            user_id, medicine, dose, time_value, instruction
        )
        state = self._state_payload(user_id)
        state["created_id"] = new_id
        return jsonify(state), 201

    def api_status(self, reminder_id):
        if not self.is_logged_in():
            return self._login_required()
        user_id = self.get_current_user_id()

        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            data = {}
        action = str(data.get("action", "")).strip()
        if action not in ACTIONS:
            return jsonify(
                {"error": "Action must be taken, skipped, or pending."}
            ), 400

        updated = self.reminder_model.set_action(user_id, reminder_id, action)
        if not updated:
            return jsonify({"error": "Reminder not found."}), 404
        return jsonify(self._state_payload(user_id))

    def api_delete(self, reminder_id):
        if not self.is_logged_in():
            return self._login_required()
        user_id = self.get_current_user_id()
        deleted = self.reminder_model.delete_for_user(user_id, reminder_id)
        if not deleted:
            return jsonify({"error": "Reminder not found."}), 404
        return jsonify(self._state_payload(user_id))

    def api_reset(self):
        if not self.is_logged_in():
            return self._login_required()
        user_id = self.get_current_user_id()
        self.reminder_model.reset_for_user(user_id, SAMPLE_REMINDERS)
        return jsonify(self._state_payload(user_id))

    def _login_required(self):
        return jsonify({"error": "Please log in to manage reminders."}), 401

    def _state_payload(self, user_id):
        reminders = [
            self._serialize_reminder(row)
            for row in self.reminder_model.list_for_user(user_id)
        ]
        history = [
            self._serialize_history(row)
            for row in self.reminder_model.history_for_user(user_id)
        ]
        return {
            "date": date.today().isoformat(),
            "reminders": reminders,
            "history": history,
        }

    def _serialize_reminder(self, row):
        return {
            "id": row["id"],
            "medicine": row["medicine_name"],
            "dose": row["dosage"],
            "time": _format_time(row["reminder_time"]),
            "instruction": row["instruction"],
            "status": row.get("status") or "pending",
        }

    def _serialize_history(self, row):
        return {
            "id": row["id"],
            "reminder_id": row.get("reminder_id"),
            "date": _format_date(row["scheduled_date"]),
            "medicine": row["medicine_name"],
            "dose": row["dosage"],
            "scheduled_time": _format_time(row["scheduled_time"]),
            "action": row["action"],
            "recorded_at": _format_datetime(row["logged_at"]),
        }
