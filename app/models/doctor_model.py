from app.models.base_model import BaseModel
from app.models.database import Database


class DoctorModel(BaseModel):
    """A doctor listed on the platform. Inherits find_by_id, find_all, etc."""

    @property
    def table(self):
        """Tell BaseModel which table to use (overrides the abstract one)."""
        return "doctors"

    def search(self, keyword="", specialty=""):
        """Find doctors by name/keyword and specialty. Falls back to find_all()."""
        keyword = keyword.strip()
        specialty = specialty.strip()

        if not keyword and not specialty:
            return self.find_all("name")

        clauses = []
        params = []

        if keyword:
            clauses.append(
                "(name LIKE %s OR specialty LIKE %s OR qualification LIKE %s OR hospital LIKE %s)"
            )
            params.extend([f"%{keyword}%"] * 4)

        if specialty:
            clauses.append("specialty LIKE %s")
            params.append(f"%{specialty}%")

        db = Database()
        results = db.fetch_all(
            f"SELECT * FROM doctors WHERE {' AND '.join(clauses)} ORDER BY name",
            tuple(params),
        )
        db.close()
        return results

    def specialties(self):
        """Every specialty on offer, for the filter dropdown."""
        db = Database()
        rows = db.fetch_all("SELECT DISTINCT specialty FROM doctors ORDER BY specialty")
        db.close()
        return [row["specialty"] for row in rows]
