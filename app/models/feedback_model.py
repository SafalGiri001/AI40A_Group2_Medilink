from app.models.base_model import BaseModel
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


class FeedbackModel(BaseModel):
    """Handles in-app user feedback and public site feedback."""

    STATUS_LABELS = {
        "new": "New",
        "reviewed": "Reviewed",
        "resolved": "Resolved",
    }
    CATEGORIES = ("General", "Facility Update", "Review Concern", "Bug Report", "Other")

    @property
    def table(self):
        return "feedback"

    @staticmethod
    def _display_date(value):
        if value is None:
            return ""
        if hasattr(value, "strftime"):
            return value.strftime("%d %b %Y")
        text = str(value)
        return text[:10] if text else ""

    def create(self, user_id, *args, **kwargs):
        if kwargs or len(args) != 2:
            return self._create_site_feedback(
                user_id,
                kwargs.get("name", args[0] if len(args) > 0 else ""),
                kwargs.get("email", args[1] if len(args) > 1 else ""),
                kwargs.get("category", args[2] if len(args) > 2 else "General"),
                kwargs.get("subject", args[3] if len(args) > 3 else ""),
                kwargs.get("message", args[4] if len(args) > 4 else ""),
            )
        return self._create_user_feedback(user_id, args[0], args[1])

    def _create_user_feedback(self, user_id, feedback_type, message):
        db = Database()
        try:
            return db.execute(
                "INSERT INTO user_feedback (user_id, feedback_type, message) "
                "VALUES (%s, %s, %s)",
                (user_id, feedback_type, message),
            )
        finally:
            db.close()

    def _create_site_feedback(self, user_id, name, email, category, subject, message):
        name = (name or "").strip()
        email = (email or "").strip()
        category = (category or "General").strip()
        subject = (subject or "").strip()
        message = (message or "").strip()

        if not name:
            return None, "Please enter your name."
        if len(name) > 100:
            return None, "Name must be 100 characters or fewer."
        if len(email) > 120:
            return None, "Email address must be 120 characters or fewer."
        if category not in self.CATEGORIES:
            category = "General"
        if not subject:
            subject = category
        if len(subject) > 180:
            return None, "Subject must be 180 characters or fewer."
        if len(message) < 5:
            return None, "Please write a short message for the MediLink team."
        if len(message) > 5000:
            return None, "Feedback message is too long (5000 characters max)."

        db = Database()
        try:
            feedback_id = db.execute(
                "INSERT INTO feedback "
                "(user_id, name, email, category, subject, message, status) "
                "VALUES (%s, %s, %s, %s, %s, %s, 'new')",
                (user_id, name, email, category, subject, message),
            )
            return feedback_id, None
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

    def find_all(self):
        db = Database()
        try:
            rows = db.fetch_all(
                "SELECT id, user_id, name, email, category, subject, message, "
                "status, created_at FROM feedback "
                "ORDER BY created_at DESC, id DESC"
            )
        finally:
            db.close()

        results = []
        for row in rows:
            item = dict(row)
            status = item.get("status") or "new"
            if status not in self.STATUS_LABELS:
                status = "new"
            item["status"] = status
            item["status_label"] = self.STATUS_LABELS[status]
            results.append(item)
        return results

    def update_status(self, feedback_id, status):
        status = (status or "").strip().lower()
        if status not in self.STATUS_LABELS:
            return "Choose a valid feedback status."

        db = Database()
        try:
            existing = db.fetch_one(
                "SELECT id FROM feedback WHERE id = %s", (feedback_id,)
            )
            if not existing:
                return "Feedback entry not found."
            db.execute(
                "UPDATE feedback SET status = %s WHERE id = %s",
                (status, feedback_id),
            )
            return None
        finally:
            db.close()

    def delete(self, feedback_id):
        db = Database()
        try:
            existing = db.fetch_one(
                "SELECT id FROM feedback WHERE id = %s", (feedback_id,)
            )
            if not existing:
                return "Feedback entry not found."
            db.execute("DELETE FROM feedback WHERE id = %s", (feedback_id,))
            return None
        finally:
            db.close()
