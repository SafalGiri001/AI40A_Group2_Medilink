from app.models.base_model import BaseModel
from app.models.database import Database


class VaultModel(BaseModel):
    """Medical report vault records, share links and emergency tag data."""

    _RECORD_COLUMNS = (
        "id, user_id, title, record_type, facility, record_date, "
        "file_name, file_path, ocr_status, created_at"
    )

    @property
    def table(self):
        return "vault_records"

    def records_for_user(self, user_id, search="", record_type=""):
        query = (
            f"SELECT {self._RECORD_COLUMNS} FROM vault_records "
            "WHERE user_id = %s"
        )
        params = [user_id]

        if search:
            like = f"%{search}%"
            query += (
                " AND (title LIKE %s OR facility LIKE %s "
                "OR record_type LIKE %s)"
            )
            params.extend([like, like, like])

        if record_type:
            query += " AND record_type = %s"
            params.append(record_type)

        query += " ORDER BY record_date DESC, id DESC"

        db = Database()
        try:
            return db.fetch_all(query, tuple(params))
        finally:
            db.close()

    def count_for_user(self, user_id):
        db = Database()
        try:
            return db.fetch_one(
                "SELECT COUNT(*) AS total FROM vault_records WHERE user_id = %s",
                (user_id,),
            )["total"]
        finally:
            db.close()

    def indexed_count_for_user(self, user_id):
        db = Database()
        try:
            return db.fetch_one(
                "SELECT COUNT(*) AS total FROM vault_records "
                "WHERE user_id = %s AND ocr_status = 'indexed'",
                (user_id,),
            )["total"]
        finally:
            db.close()

    def record_types_for_user(self, user_id):
        db = Database()
        try:
            rows = db.fetch_all(
                "SELECT DISTINCT record_type FROM vault_records "
                "WHERE user_id = %s ORDER BY record_type",
                (user_id,),
            )
            return [row["record_type"] for row in rows]
        finally:
            db.close()

    def record_by_id_for_user(self, record_id, user_id):
        db = Database()
        try:
            return db.fetch_one(
                f"SELECT {self._RECORD_COLUMNS} FROM vault_records "
                "WHERE id = %s AND user_id = %s",
                (record_id, user_id),
            )
        finally:
            db.close()

    def file_for_record(self, record_id, user_id):
        db = Database()
        try:
            return db.fetch_one(
                "SELECT id, file_name, file_mime, file_data, file_path "
                "FROM vault_records WHERE id = %s AND user_id = %s",
                (record_id, user_id),
            )
        finally:
            db.close()

    def add_record(
        self,
        user_id,
        title,
        record_type,
        facility,
        record_date,
        ocr_status="indexed",
        file_name=None,
        file_path=None,
        file_data=None,
        file_mime=None,
    ):
        db = Database()
        try:
            return db.execute(
                "INSERT INTO vault_records "
                "(user_id, title, record_type, facility, record_date, "
                "file_name, file_path, file_data, file_mime, ocr_status) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    user_id,
                    title,
                    record_type,
                    facility or None,
                    record_date,
                    file_name,
                    file_path,
                    file_data,
                    file_mime,
                    ocr_status,
                ),
            )
        finally:
            db.close()

    def update_record(
        self,
        record_id,
        user_id,
        title,
        record_type,
        facility,
        record_date,
        file_name=None,
        file_data=None,
        file_mime=None,
    ):
        db = Database()
        try:
            existing = db.fetch_one(
                "SELECT id FROM vault_records WHERE id = %s AND user_id = %s",
                (record_id, user_id),
            )
            if not existing:
                return False
            query = (
                "UPDATE vault_records SET title = %s, record_type = %s, "
                "facility = %s, record_date = %s"
            )
            params = [title, record_type, facility or None, record_date]
            if file_data is not None:
                query += (
                    ", file_name = %s, file_path = NULL, file_data = %s, "
                    "file_mime = %s"
                )
                params.extend([file_name, file_data, file_mime])
            query += " WHERE id = %s AND user_id = %s"
            params.extend([record_id, user_id])
            db.execute(query, tuple(params))
            return True
        finally:
            db.close()

    def health_profile_for_user(self, user_id):
        db = Database()
        try:
            return db.fetch_one(
                "SELECT id, user_id, blood_group, allergies, updated_at "
                "FROM patient_health_profiles WHERE user_id = %s",
                (user_id,),
            )
        finally:
            db.close()

    def patient_code_for_user(self, user_id):
        db = Database()
        try:
            row = db.fetch_one(
                "SELECT patient_code FROM patients WHERE user_id = %s "
                "ORDER BY id LIMIT 1",
                (user_id,),
            )
            return row["patient_code"] if row else None
        finally:
            db.close()

    def active_share_links(self, user_id):
        db = Database()
        try:
            return db.fetch_all(
                "SELECT id, user_id, recipient, scope, access_token, "
                "expires_at, is_active, created_at "
                "FROM vault_share_links "
                "WHERE user_id = %s AND is_active = 1 "
                "ORDER BY created_at DESC, id DESC",
                (user_id,),
            )
        finally:
            db.close()

    def add_share_link(self, user_id, recipient, scope, access_token, expires_at=None):
        db = Database()
        try:
            return db.execute(
                "INSERT INTO vault_share_links "
                "(user_id, recipient, scope, access_token, expires_at, is_active) "
                "VALUES (%s, %s, %s, %s, %s, 1)",
                (user_id, recipient, scope, access_token, expires_at),
            )
        finally:
            db.close()

    def revoke_share_link(self, link_id, user_id):
        db = Database()
        try:
            existing = db.fetch_one(
                "SELECT id FROM vault_share_links "
                "WHERE id = %s AND user_id = %s AND is_active = 1",
                (link_id, user_id),
            )
            if not existing:
                return False
            db.execute(
                "UPDATE vault_share_links SET is_active = 0 "
                "WHERE id = %s AND user_id = %s",
                (link_id, user_id),
            )
            return True
        finally:
            db.close()
