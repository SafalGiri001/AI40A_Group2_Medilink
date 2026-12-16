from app.models.base_model import BaseModel
from app.models.database import Database


class PrescriptionModel(BaseModel):
    """Prescriptions, their medicines, and the reads the conflict checker needs."""

    _MEDICINE_COLUMNS = (
        "m.id, p.user_id, m.medicine_name, m.dosage, m.frequency, m.instructions, "
        "p.doctor_name AS prescribed_by, p.prescription_date AS prescribed_date, "
        "p.status, p.created_at"
    )

    @property
    def table(self):
        return "prescriptions"

    # Reads used by the prescription conflict checker (one row per medicine).

    def for_user(self, user_id):
        db = Database()
        try:
            return db.fetch_all(
                f"SELECT {self._MEDICINE_COLUMNS} FROM prescription_medicines m "
                "JOIN prescriptions p ON p.id = m.prescription_id "
                "WHERE p.user_id = %s "
                "ORDER BY p.prescription_date DESC, m.id DESC",
                (user_id,),
            )
        finally:
            db.close()

    def active_for_user(self, user_id):
        db = Database()
        try:
            return db.fetch_all(
                f"SELECT {self._MEDICINE_COLUMNS} FROM prescription_medicines m "
                "JOIN prescriptions p ON p.id = m.prescription_id "
                "WHERE p.user_id = %s AND p.status = 'active' "
                "ORDER BY p.prescription_date DESC, m.id DESC",
                (user_id,),
            )
        finally:
            db.close()

    # Prescription records, one row per prescription.

    def list_for_user(self, user_id, search="", date_from=None, date_to=None):
        """This user's prescriptions, newest first, each with its medicine count."""
        clauses = ["p.user_id = %s"]
        params = [user_id]

        if search:
            clauses.append(
                "(p.doctor_name LIKE %s OR p.hospital_name LIKE %s OR EXISTS ("
                "SELECT 1 FROM prescription_medicines s "
                "WHERE s.prescription_id = p.id AND s.medicine_name LIKE %s))"
            )
            params.extend([f"%{search}%"] * 3)

        if date_from:
            clauses.append("p.prescription_date >= %s")
            params.append(date_from)

        if date_to:
            clauses.append("p.prescription_date <= %s")
            params.append(date_to)

        db = Database()
        try:
            return db.fetch_all(
                "SELECT p.id, p.doctor_name, p.hospital_name, p.prescription_date, "
                "p.file_path, p.notes, p.created_at, "
                "(SELECT COUNT(*) FROM prescription_medicines m "
                " WHERE m.prescription_id = p.id) AS medicine_count "
                "FROM prescriptions p "
                f"WHERE {' AND '.join(clauses)} "
                "ORDER BY p.prescription_date DESC, p.id DESC",
                tuple(params),
            )
        finally:
            db.close()

    def get_for_user(self, user_id, prescription_id):
        """One prescription with its medicines, or None when it is not this user's."""
        db = Database()
        try:
            prescription = db.fetch_one(
                "SELECT id, user_id, doctor_name, hospital_name, prescription_date, "
                "file_path, notes, status, created_at "
                "FROM prescriptions WHERE id = %s AND user_id = %s",
                (prescription_id, user_id),
            )
            if not prescription:
                return None

            prescription["medicines"] = db.fetch_all(
                "SELECT id, medicine_name, dosage, frequency, duration, instructions "
                "FROM prescription_medicines WHERE prescription_id = %s ORDER BY id",
                (prescription_id,),
            )
            return prescription
        finally:
            db.close()

    def summary_for_user(self, user_id):
        """Totals shown at the top of the prescription page."""
        db = Database()
        try:
            return db.fetch_one(
                "SELECT COUNT(*) AS total_prescriptions, "
                "(SELECT COUNT(*) FROM prescription_medicines m "
                " JOIN prescriptions q ON q.id = m.prescription_id "
                " WHERE q.user_id = %s) AS total_medicines, "
                "MAX(prescription_date) AS latest_date "
                "FROM prescriptions WHERE user_id = %s",
                (user_id, user_id),
            )
        finally:
            db.close()

    def create(self, user_id, doctor_name, hospital_name, prescription_date,
               file_path, notes, medicines):
        """Save a prescription and its medicines together. Returns the new id."""
        db = Database()
        try:
            with db.transaction():
                prescription_id = db.execute(
                    "INSERT INTO prescriptions "
                    "(user_id, doctor_name, hospital_name, prescription_date, "
                    " file_path, notes) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (
                        user_id,
                        doctor_name,
                        hospital_name,
                        prescription_date,
                        file_path,
                        notes,
                    ),
                )
                for medicine in medicines:
                    db.execute(
                        "INSERT INTO prescription_medicines "
                        "(prescription_id, medicine_name, dosage, frequency, "
                        " duration, instructions) "
                        "VALUES (%s, %s, %s, %s, %s, %s)",
                        (
                            prescription_id,
                            medicine["medicine_name"],
                            medicine["dosage"],
                            medicine["frequency"],
                            medicine["duration"],
                            medicine["instructions"],
                        ),
                    )
            return prescription_id
        finally:
            db.close()

    def update(self, user_id, prescription_id, doctor_name, hospital_name,
               prescription_date, file_path, notes, medicines):
        """Replace a prescription's details and medicines. False when it is not this user's."""
        db = Database()
        try:
            with db.transaction():
                owned = db.fetch_one(
                    "SELECT id FROM prescriptions WHERE id = %s AND user_id = %s",
                    (prescription_id, user_id),
                )
                if not owned:
                    return False

                db.execute(
                    "UPDATE prescriptions SET doctor_name = %s, hospital_name = %s, "
                    "prescription_date = %s, file_path = %s, notes = %s "
                    "WHERE id = %s AND user_id = %s",
                    (
                        doctor_name,
                        hospital_name,
                        prescription_date,
                        file_path,
                        notes,
                        prescription_id,
                        user_id,
                    ),
                )
                db.execute(
                    "DELETE FROM prescription_medicines WHERE prescription_id = %s",
                    (prescription_id,),
                )
                for medicine in medicines:
                    db.execute(
                        "INSERT INTO prescription_medicines "
                        "(prescription_id, medicine_name, dosage, frequency, "
                        " duration, instructions) "
                        "VALUES (%s, %s, %s, %s, %s, %s)",
                        (
                            prescription_id,
                            medicine["medicine_name"],
                            medicine["dosage"],
                            medicine["frequency"],
                            medicine["duration"],
                            medicine["instructions"],
                        ),
                    )
            return True
        finally:
            db.close()

    def delete(self, user_id, prescription_id):
        """Delete one of this user's prescriptions and its medicines.

        Returns the stored file name so the caller can remove it, an empty
        string when there was no file, or False when it is not this user's.
        """
        db = Database()
        try:
            with db.transaction():
                owned = db.fetch_one(
                    "SELECT file_path FROM prescriptions WHERE id = %s AND user_id = %s",
                    (prescription_id, user_id),
                )
                if not owned:
                    return False

                db.execute(
                    "DELETE FROM prescription_medicines WHERE prescription_id = %s",
                    (prescription_id,),
                )
                db.execute(
                    "DELETE FROM prescriptions WHERE id = %s AND user_id = %s",
                    (prescription_id, user_id),
                )
            return owned["file_path"] or ""
        finally:
            db.close()
