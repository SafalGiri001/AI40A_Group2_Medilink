from app.models.base_model import BaseModel
from app.models.database import Database


class PrescriptionModel(BaseModel):
    """Read access to prescription records shared with the prescription feature."""

    _COLUMNS = (
        "id, user_id, medicine_name, dosage, frequency, instructions, "
        "prescribed_by, prescribed_date, status, created_at"
    )

    @property
    def table(self):
        return "prescriptions"

    def for_user(self, user_id):
        db = Database()
        try:
            return db.fetch_all(
                f"SELECT {self._COLUMNS} FROM prescriptions "
                "WHERE user_id = %s ORDER BY prescribed_date DESC, id DESC",
                (user_id,),
            )
        finally:
            db.close()

    def active_for_user(self, user_id):
        db = Database()
        try:
            return db.fetch_all(
                f"SELECT {self._COLUMNS} FROM prescriptions "
                "WHERE user_id = %s AND status = 'active' "
                "ORDER BY prescribed_date DESC, id DESC",
                (user_id,),
            )
        finally:
            db.close()
