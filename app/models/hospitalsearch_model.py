from app.models.base_model import BaseModel
from app.models.database import Database


class HospitalModel(BaseModel):
    """Hospitals shown and filtered on the hospital search page."""

    @property
    def table(self):
        return "hospital_directory"

    @classmethod
    def search(cls, keyword="", city="", category="", open_24_7=None):
        """Return matching hospitals filtered by keyword, city, category, and/or 24/7 status."""
        sql = """
            SELECT
                id,
                slug,
                name,
                category,
                category_label,
                city,
                address,
                phone,
                specialty,
                services_summary,
                hours_text,
                open_24_7,
                lat,
                lng
            FROM hospital_directory
            WHERE 1=1
        """
        params = []

        if keyword:
            like = f"%{keyword}%"
            sql += (
                " AND ("
                "name LIKE %s OR city LIKE %s OR address LIKE %s "
                "OR specialty LIKE %s OR services_summary LIKE %s OR category_label LIKE %s"
                ")"
            )
            params.extend([like, like, like, like, like, like])

        if city:
            sql += " AND city = %s"
            params.append(city)

        if category:
            sql += " AND category = %s"
            params.append(category)

        if open_24_7:
            sql += " AND open_24_7 = 1"

        sql += " ORDER BY name ASC, id ASC"

        db = Database()
        try:
            return db.fetch_all(sql, params)
        finally:
            db.close()

    @classmethod
    def cities(cls):
        """Return distinct non-empty hospital cities in display order."""
        db = Database()
        try:
            rows = db.fetch_all(
                """
                SELECT DISTINCT city
                FROM hospital_directory
                WHERE city IS NOT NULL AND city != ''
                ORDER BY city ASC
                """
            )
        finally:
            db.close()

        return [row["city"] for row in rows]