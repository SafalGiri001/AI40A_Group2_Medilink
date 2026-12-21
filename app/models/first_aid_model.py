from app.models.base_model import BaseModel
from app.models.database import Database


class FirstAidModel(BaseModel):
    """Reads first aid guides and their ordered steps from the database."""

    @property
    def table(self):
        return "first_aid_guides"

    def find_guide(self, slug):
        db = Database()
        try:
            guide = db.fetch_one(
                """
                SELECT *
                FROM first_aid_guides
                WHERE slug = %s
                """,
                (slug,),
            )
            if not guide:
                return None

            items = db.fetch_all(
                """
                SELECT item_type, item_order, content
                FROM first_aid_guide_items
                WHERE guide_id = %s
                ORDER BY item_type, item_order
                """,
                (guide["guide_id"],),
            )
        finally:
            db.close()

        guide["steps"] = [
            item["content"] for item in items if item["item_type"] == "step"
        ]
        guide["avoid"] = [
            item["content"] for item in items if item["item_type"] == "avoid"
        ]
        return guide
