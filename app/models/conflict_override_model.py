import json

from app.models.base_model import BaseModel
from app.models.database import Database


class ConflictOverrideModel(BaseModel):
    """Documented practitioner overrides for detected checker alerts."""

    @property
    def table(self):
        return "conflict_overrides"

    def recent_for_user(self, user_id, limit=5):
        db = Database()
        try:
            rows = db.fetch_all(
                "SELECT id, user_id, practitioner_id, practitioner_role, "
                "medicines, alerts, justification, created_at "
                "FROM conflict_overrides WHERE user_id = %s "
                "ORDER BY created_at DESC, id DESC LIMIT %s",
                (user_id, int(limit)),
            )
        finally:
            db.close()

        for row in rows:
            for field in ("medicines", "alerts"):
                try:
                    row[field] = json.loads(row[field] or "[]")
                except (TypeError, ValueError):
                    row[field] = []
        return rows

    def create(self, user_id, practitioner_id, practitioner_role, medicines,
               alerts, justification):
        db = Database()
        try:
            return db.execute(
                "INSERT INTO conflict_overrides "
                "(user_id, practitioner_id, practitioner_role, medicines, "
                " alerts, justification) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (
                    user_id,
                    practitioner_id,
                    practitioner_role,
                    json.dumps(list(medicines or [])),
                    json.dumps(alerts or []),
                    justification,
                ),
            )
        finally:
            db.close()
