from app.models.base_model import BaseModel
from app.models.database import Database
from app.utils.follow_up_reminders import FOLLOW_UP_TYPE

EVENT_TYPES = ("appointment", "reminder", "follow_up")


class CalendarModel(BaseModel):
    """Personal calendar events and reminders scoped to one user."""

    _COLUMNS = (
        "id, user_id, event_type, title, category, event_date, start_time, "
        "end_time, provider, location, reminder, notes, status, created_at, "
        "snoozed_until, dismissed_at"
    )

    @property
    def table(self):
        return "calendar_events"

    def events_for_user(self, user_id):
        db = Database()
        try:
            return db.fetch_all(
                f"SELECT {self._COLUMNS} FROM calendar_events "
                "WHERE user_id = %s ORDER BY event_date, start_time, id",
                (user_id,),
            )
        finally:
            db.close()

    def follow_up_reminders_for_user(self, user_id):
        db = Database()
        try:
            return db.fetch_all(
                f"SELECT {self._COLUMNS} FROM calendar_events "
                "WHERE user_id = %s AND event_type = %s "
                "ORDER BY event_date, start_time, id",
                (user_id, FOLLOW_UP_TYPE),
            )
        finally:
            db.close()

    def find_for_user(self, event_id, user_id):
        db = Database()
        try:
            return db.fetch_one(
                f"SELECT {self._COLUMNS} FROM calendar_events "
                "WHERE id = %s AND user_id = %s",
                (event_id, user_id),
            )
        finally:
            db.close()

    def create_event(self, user_id, data):
        db = Database()
        try:
            event_id = db.execute(
                """
                INSERT INTO calendar_events
                    (user_id, event_type, title, category, event_date, start_time,
                     end_time, provider, location, reminder, notes, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    user_id,
                    data["type"],
                    data["title"],
                    data["category"],
                    data["date"],
                    data["start"],
                    data["end"] or None,
                    data["provider"],
                    data["location"],
                    data["reminder"],
                    data["notes"],
                    data["status"],
                ),
            )
            return db.fetch_one(
                f"SELECT {self._COLUMNS} FROM calendar_events "
                "WHERE id = %s AND user_id = %s",
                (event_id, user_id),
            )
        finally:
            db.close()

    def update_event(self, event_id, user_id, data):
        db = Database()
        try:
            existing = db.fetch_one(
                "SELECT id FROM calendar_events WHERE id = %s AND user_id = %s",
                (event_id, user_id),
            )
            if not existing:
                return None

            db.execute(
                """
                UPDATE calendar_events
                SET event_type = %s, title = %s, category = %s, event_date = %s,
                    start_time = %s, end_time = %s, provider = %s, location = %s,
                    reminder = %s, notes = %s, status = %s,
                    snoozed_until = NULL, dismissed_at = NULL
                WHERE id = %s AND user_id = %s
                """,
                (
                    data["type"],
                    data["title"],
                    data["category"],
                    data["date"],
                    data["start"],
                    data["end"] or None,
                    data["provider"],
                    data["location"],
                    data["reminder"],
                    data["notes"],
                    data["status"],
                    event_id,
                    user_id,
                ),
            )
            return db.fetch_one(
                f"SELECT {self._COLUMNS} FROM calendar_events "
                "WHERE id = %s AND user_id = %s",
                (event_id, user_id),
            )
        finally:
            db.close()

    def snooze_event(self, event_id, user_id, snoozed_until):
        db = Database()
        try:
            existing = db.fetch_one(
                "SELECT id FROM calendar_events "
                "WHERE id = %s AND user_id = %s AND event_type = %s",
                (event_id, user_id, FOLLOW_UP_TYPE),
            )
            if not existing:
                return None
            db.execute(
                """
                UPDATE calendar_events
                SET snoozed_until = %s, dismissed_at = NULL, status = 'Active'
                WHERE id = %s AND user_id = %s AND event_type = %s
                """,
                (snoozed_until, event_id, user_id, FOLLOW_UP_TYPE),
            )
            return db.fetch_one(
                f"SELECT {self._COLUMNS} FROM calendar_events "
                "WHERE id = %s AND user_id = %s",
                (event_id, user_id),
            )
        finally:
            db.close()

    def dismiss_event(self, event_id, user_id, dismissed_at):
        db = Database()
        try:
            existing = db.fetch_one(
                "SELECT id FROM calendar_events "
                "WHERE id = %s AND user_id = %s AND event_type = %s",
                (event_id, user_id, FOLLOW_UP_TYPE),
            )
            if not existing:
                return None
            db.execute(
                """
                UPDATE calendar_events
                SET status = 'Dismissed', dismissed_at = %s, snoozed_until = NULL
                WHERE id = %s AND user_id = %s AND event_type = %s
                """,
                (dismissed_at, event_id, user_id, FOLLOW_UP_TYPE),
            )
            return db.fetch_one(
                f"SELECT {self._COLUMNS} FROM calendar_events "
                "WHERE id = %s AND user_id = %s",
                (event_id, user_id),
            )
        finally:
            db.close()

    def delete_event(self, event_id, user_id):
        db = Database()
        try:
            existing = db.fetch_one(
                "SELECT id FROM calendar_events WHERE id = %s AND user_id = %s",
                (event_id, user_id),
            )
            if not existing:
                return False
            db.execute(
                "DELETE FROM calendar_events WHERE id = %s AND user_id = %s",
                (event_id, user_id),
            )
            return True
        finally:
            db.close()
