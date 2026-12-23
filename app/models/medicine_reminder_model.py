from datetime import date, timedelta

from app.models.base_model import BaseModel
from app.models.database import Database


def _time_text(value):
    if isinstance(value, timedelta):
        total_seconds = int(value.total_seconds())
        hours = (total_seconds // 3600) % 24
        minutes = (total_seconds % 3600) // 60
        return f"{hours:02d}:{minutes:02d}"
    if hasattr(value, "strftime"):
        return value.strftime("%H:%M")
    text = str(value or "")
    return text[:5] if len(text) >= 5 else text


class MedicineReminderModel(BaseModel):
    """Medicine reminder schedules and adherence logs scoped to a user."""

    _REMINDER_COLUMNS = (
        "id, user_id, medicine_name, dosage, reminder_time, instruction"
    )
    _HISTORY_COLUMNS = (
        "id, user_id, reminder_id, medicine_name, dosage, scheduled_time, "
        "instruction, action, scheduled_date, logged_at"
    )

    @property
    def table(self):
        return "medicine_reminders"

    def list_for_user(self, user_id, today=None):
        day = today or date.today()
        db = Database()
        try:
            return db.fetch_all(
                """
                SELECT r.id, r.user_id, r.medicine_name, r.dosage,
                       r.reminder_time, r.instruction,
                       COALESCE(l.action, 'pending') AS status
                FROM medicine_reminders r
                LEFT JOIN medicine_reminder_logs l
                  ON l.reminder_id = r.id AND l.scheduled_date = %s
                WHERE r.user_id = %s
                ORDER BY r.reminder_time ASC, r.medicine_name ASC, r.id ASC
                """,
                (day, user_id),
            )
        finally:
            db.close()

    def history_for_user(self, user_id, limit=200):
        db = Database()
        try:
            return db.fetch_all(
                f"""
                SELECT {self._HISTORY_COLUMNS}
                FROM medicine_reminder_logs
                WHERE user_id = %s
                ORDER BY logged_at DESC, id DESC
                LIMIT %s
                """,
                (user_id, int(limit)),
            )
        finally:
            db.close()

    def create(self, user_id, medicine_name, dosage, reminder_time, instruction):
        db = Database()
        try:
            return db.execute(
                """
                INSERT INTO medicine_reminders
                    (user_id, medicine_name, dosage, reminder_time, instruction)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (user_id, medicine_name, dosage, reminder_time, instruction),
            )
        finally:
            db.close()

    def set_action(self, user_id, reminder_id, action, today=None):
        day = today or date.today()
        db = Database()
        try:
            with db.transaction():
                reminder = db.fetch_one(
                    f"""
                    SELECT {self._REMINDER_COLUMNS}
                    FROM medicine_reminders
                    WHERE id = %s AND user_id = %s
                    """,
                    (reminder_id, user_id),
                )
                if not reminder:
                    return False

                if action == "pending":
                    db.execute(
                        """
                        DELETE FROM medicine_reminder_logs
                        WHERE reminder_id = %s AND user_id = %s
                          AND scheduled_date = %s
                        """,
                        (reminder_id, user_id, day),
                    )
                    return True

                scheduled_time = _time_text(reminder["reminder_time"])
                db.execute(
                    """
                    INSERT INTO medicine_reminder_logs
                        (user_id, reminder_id, medicine_name, dosage,
                         scheduled_time, instruction, action, scheduled_date,
                         logged_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NOW())
                    ON DUPLICATE KEY UPDATE
                        medicine_name = VALUES(medicine_name),
                        dosage = VALUES(dosage),
                        scheduled_time = VALUES(scheduled_time),
                        instruction = VALUES(instruction),
                        action = VALUES(action),
                        logged_at = NOW()
                    """,
                    (
                        user_id,
                        reminder_id,
                        reminder["medicine_name"],
                        reminder["dosage"],
                        scheduled_time,
                        reminder["instruction"],
                        action,
                        day,
                    ),
                )
                return True
        finally:
            db.close()

    def delete_for_user(self, user_id, reminder_id):
        db = Database()
        try:
            with db.transaction():
                db.execute(
                    "DELETE FROM medicine_reminders WHERE id = %s AND user_id = %s",
                    (reminder_id, user_id),
                )
                row = db.fetch_one("SELECT ROW_COUNT() AS affected")
                return bool(row and row["affected"])
        finally:
            db.close()

    def reset_for_user(self, user_id, sample_reminders):
        db = Database()
        try:
            with db.transaction():
                db.execute(
                    "DELETE FROM medicine_reminder_logs WHERE user_id = %s",
                    (user_id,),
                )
                db.execute(
                    "DELETE FROM medicine_reminders WHERE user_id = %s",
                    (user_id,),
                )
                for item in sample_reminders:
                    db.execute(
                        """
                        INSERT INTO medicine_reminders
                            (user_id, medicine_name, dosage, reminder_time,
                             instruction)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (
                            user_id,
                            item["medicine"],
                            item["dose"],
                            item["time"],
                            item["instruction"],
                        ),
                    )
            return True
        finally:
            db.close()
