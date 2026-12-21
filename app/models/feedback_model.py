from app.models.database import Database


FEEDBACK_TYPES = (
    ("problem", "Problem", "Report something that is not working."),
    ("suggestion", "Suggestion", "Share an idea that would improve MediLink."),
    ("compliment", "Compliment", "Tell us what worked well for you."),
)

STATUS_LABELS = {
    "new": "Received",
    "reviewed": "Reviewed",
    "resolved": "Resolved",
}


class FeedbackModel:
    @staticmethod
    def _display_date(value):
        if value is None:
            return ""
        if hasattr(value, "strftime"):
            return value.strftime("%d %b %Y")
        text = str(value)
        return text[:10] if text else ""

    def create(self, user_id, feedback_type, message):
        db = Database()
        try:
            return db.execute(
                "INSERT INTO user_feedback (user_id, feedback_type, message) "
                "VALUES (%s, %s, %s)",
                (user_id, feedback_type, message),
            )
        finally:
            db.close()

    def recent_for_user(self, user_id, limit=5):
        db = Database()
        try:
            rows = db.fetch_all(
                "SELECT id, feedback_type, message, status, created_at "
                "FROM user_feedback WHERE user_id = %s "
                "ORDER BY created_at DESC, id DESC LIMIT %s",
                (user_id, limit),
            )
        finally:
            db.close()

        for row in rows:
            row["display_date"] = self._display_date(row.get("created_at"))
        return rows
