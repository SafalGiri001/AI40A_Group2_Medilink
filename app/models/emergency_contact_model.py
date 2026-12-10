from app.models.base_model import BaseModel
from app.models.database import Database


class EmergencyContactModel(BaseModel):
    """Emergency contacts shown on both emergency pages."""

    @property
    def table(self):
        return "emergency_contacts"

    @classmethod
    def grouped(cls):
        """Return contacts grouped by category, in display order."""
        db = Database()
        try:
            rows = db.fetch_all(
                """
                SELECT category, title, description, phone
                FROM emergency_contacts
                ORDER BY category_order, item_order, id
                """
            )
        finally:
            db.close()

        groups = {}
        for row in rows:
            groups.setdefault(row["category"], []).append(
                {
                    "title": row["title"],
                    "desc": row["description"],
                    "phone": row["phone"],
                }
            )

        return [
            {"category": category, "items": items}
            for category, items in groups.items()
        ]
