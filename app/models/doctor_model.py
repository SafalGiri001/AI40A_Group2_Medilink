
from app.models.base_model import BaseModel
from app.models.database import Database


class DoctorModel(BaseModel):

    @property
    def table(self):
        return "doctors"

    def search(self, keyword="", specialty=""):
        keyword = keyword.strip()
        specialty = specialty.strip()

        db = Database()

        try:
            query = "SELECT * FROM doctors"
            conditions = []
            params = []

            if keyword:
                conditions.append(
                    "(name LIKE %s OR specialty LIKE %s "
                    "OR qualification LIKE %s OR hospital LIKE %s)"
                )
                params.extend([f"%{keyword}%"] * 4)

            if specialty:
                conditions.append("specialty LIKE %s")
                params.append(f"%{specialty}%")

            if conditions:
                query += " WHERE " + " AND ".join(conditions)

            query += " ORDER BY id ASC"

            return db.fetch_all(query, tuple(params))

        finally:
            db.close()

    def specialties(self):
        db = Database()

        try:
            rows = db.fetch_all(
                "SELECT name FROM specialties ORDER BY name ASC"
            )
            return [row["name"] for row in rows]

        finally:
            db.close()
