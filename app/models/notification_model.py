from app.models.base_model import BaseModel
from app.models.database import Database


NOTIFICATION_CATEGORIES = ("direct", "watching")

DEMO_NOTIFICATIONS = (
    {
        "group_code": "VAULT-02",
        "category": "direct",
        "status": "In progress",
        "message": "Your health vault is ready for reports and prescriptions.",
        "link": "/vault",
        "minutes_ago": 4,
    },
    {
        "group_code": "RX-01",
        "category": "direct",
        "status": "Action needed",
        "message": "Review your prescription records and keep your medication list up to date.",
        "link": "/prescriptions",
        "minutes_ago": 18,
    },
    {
        "group_code": "PROFILE-03",
        "category": "direct",
        "status": "Completed",
        "message": "Your MediLink profile is set up. Keep your contact details updated.",
        "link": "/profile",
        "minutes_ago": 42,
    },
    {
        "group_code": "MAP-04",
        "category": "watching",
        "status": "Completed",
        "message": "Trauma centres are available on the interactive map.",
        "link": "/map",
        "minutes_ago": 65,
    },
    {
        "group_code": "AID-05",
        "category": "watching",
        "status": "In progress",
        "message": "First aid guides are ready whenever you need quick guidance.",
        "link": "/first-aid",
        "minutes_ago": 90,
    },
    {
        "group_code": "AID-05",
        "category": "watching",
        "status": "Completed",
        "message": "First aid guides were added to your MediLink home.",
        "link": "/first-aid",
        "minutes_ago": 120,
    },
    {
        "group_code": "AID-05",
        "category": "watching",
        "status": "Completed",
        "message": "First aid quick steps are organized by category.",
        "link": "/first-aid",
        "minutes_ago": 150,
    },
)


class NotificationModel(BaseModel):
    @property
    def table(self):
        return "notifications"

    def list_for_user(self, user_id, limit=80):
        db = Database()
        try:
            rows = db.fetch_all(
                """
                SELECT id, group_code, category, status, message, link,
                       created_at, read_at
                FROM notifications
                WHERE user_id = %s AND created_at <= NOW()
                ORDER BY created_at DESC, id DESC
                LIMIT %s
                """,
                (int(user_id), int(limit)),
            )
            return rows or []
        finally:
            db.close()

    def count_all(self, user_id):
        db = Database()
        try:
            row = db.fetch_one(
                "SELECT COUNT(*) AS total FROM notifications "
                "WHERE user_id = %s AND created_at <= NOW()",
                (int(user_id),),
            )
            return int(row["total"] if row else 0)
        finally:
            db.close()

    @staticmethod
    def _fields(
        group_code="ML-01",
        category="direct",
        status="In progress",
        message="",
        link="",
    ):
        if category not in NOTIFICATION_CATEGORIES:
            category = "direct"
        return (
            (group_code or "ML-01")[:30],
            category,
            (status or "In progress")[:40],
            (message or "You have a new MediLink update.")[:500],
            (link or "")[:255],
        )

    def create(
        self,
        user_id,
        group_code="ML-01",
        category="direct",
        status="In progress",
        message="",
        link="",
    ):
        db = Database()
        try:
            db.execute(
                """
                INSERT INTO notifications
                    (user_id, group_code, category, status, message, link)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    int(user_id),
                    *self._fields(group_code, category, status, message, link),
                ),
            )
        finally:
            db.close()

    def replace_calendar_event(self, user_id, event_id, notifications):
        """Replace scheduled calendar notifications for one event."""
        group_code = f"CAL-{int(event_id)}"[:30]
        db = Database()
        try:
            with db.transaction():
                db.execute(
                    """
                    DELETE FROM notifications
                    WHERE user_id = %s AND group_code = %s
                    """,
                    (int(user_id), group_code),
                )
                for item in notifications or ():
                    fields = self._fields(
                        group_code=group_code,
                        category=item.get("category", "direct"),
                        status=item.get("status", "Reminder"),
                        message=item.get("message", ""),
                        link=item.get("link", "/calendar"),
                    )
                    created_at = item.get("created_at")
                    if created_at is None:
                        db.execute(
                            """
                            INSERT INTO notifications
                                (user_id, group_code, category, status, message, link)
                            VALUES (%s, %s, %s, %s, %s, %s)
                            """,
                            (int(user_id), *fields),
                        )
                    else:
                        db.execute(
                            """
                            INSERT INTO notifications
                                (user_id, group_code, category, status, message,
                                 link, created_at)
                            VALUES (%s, %s, %s, %s, %s, %s, %s)
                            """,
                            (int(user_id), *fields, created_at),
                        )
        finally:
            db.close()

    def mark_read(self, notification_id, user_id):
        db = Database()
        try:
            db.execute(
                """
                UPDATE notifications
                SET read_at = COALESCE(read_at, NOW())
                WHERE id = %s AND user_id = %s
                """,
                (int(notification_id), int(user_id)),
            )
        finally:
            db.close()

    def mark_all_read(self, user_id):
        db = Database()
        try:
            db.execute(
                """
                UPDATE notifications
                SET read_at = NOW()
                WHERE user_id = %s AND read_at IS NULL AND created_at <= NOW()
                """,
                (int(user_id),),
            )
        finally:
            db.close()

    def clear(self, notification_id, user_id):
        db = Database()
        try:
            db.execute(
                """
                DELETE FROM notifications
                WHERE id = %s AND user_id = %s
                """,
                (int(notification_id), int(user_id)),
            )
        finally:
            db.close()

    def clear_all(self, user_id):
        db = Database()
        try:
            db.execute(
                "DELETE FROM notifications WHERE user_id = %s",
                (int(user_id),),
            )
        finally:
            db.close()

    def seed_demo_if_empty(self, user_id):
        db = Database()
        try:
            with db.transaction():
                db.fetch_one(
                    "SELECT id FROM users WHERE id = %s FOR UPDATE",
                    (int(user_id),),
                )
                row = db.fetch_one(
                    "SELECT COUNT(*) AS total FROM notifications WHERE user_id = %s",
                    (int(user_id),),
                )
                if row and int(row["total"]) > 0:
                    return False

                for item in DEMO_NOTIFICATIONS:
                    db.execute(
                        """
                        INSERT INTO notifications
                            (user_id, group_code, category, status, message,
                             link, created_at)
                        VALUES (%s, %s, %s, %s, %s, %s,
                                DATE_SUB(NOW(), INTERVAL %s MINUTE))
                        """,
                        (
                            int(user_id),
                            item["group_code"],
                            item["category"],
                            item["status"],
                            item["message"],
                            item["link"],
                            int(item["minutes_ago"]),
                        ),
                    )
            return True
        finally:
            db.close()

    @staticmethod
    def serialize(row):
        created_at = row.get("created_at")
        read_at = row.get("read_at")
        return {
            "id": int(row["id"]),
            "group_code": row.get("group_code") or "ML-01",
            "category": row.get("category") or "direct",
            "status": row.get("status") or "In progress",
            "message": row.get("message") or "",
            "link": row.get("link") or "",
            "created_at": created_at.isoformat() if created_at else None,
            "read_at": read_at.isoformat() if read_at else None,
            "is_read": read_at is not None,
        }
