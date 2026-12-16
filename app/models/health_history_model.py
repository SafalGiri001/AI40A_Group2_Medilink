from app.models.base_model import BaseModel
from app.models.database import Database

RECORD_TYPES = ("diagnosis", "treatment", "report")


class HealthHistoryModel(BaseModel):
    """Patient health history records scoped to a single user."""

    _COLUMNS = (
        "id, user_id, record_type, title, description, provider, "
        "record_date, created_at"
    )

    @property
    def table(self):
        return "health_history"

    def for_user(self, user_id, query="", record_type=""):
        sql = f"SELECT {self._COLUMNS} FROM health_history WHERE user_id = %s"
        params = [user_id]

        if record_type in RECORD_TYPES:
            sql += " AND record_type = %s"
            params.append(record_type)

        search = " ".join(str(query or "").split())
        if search:
            like = f"%{search}%"
            sql += (
                " AND (title LIKE %s OR description LIKE %s "
                "OR provider LIKE %s)"
            )
            params.extend([like, like, like])

        sql += " ORDER BY record_date DESC, id DESC"

        db = Database()
        try:
            return db.fetch_all(sql, tuple(params))
        finally:
            db.close()