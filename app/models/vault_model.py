from app.models.base_model import BaseModel
from app.models.database import Database


class VaultModel(BaseModel):
    """Medical report vault records, share links and emergency tag data."""

    _RECORD_COLUMNS = (
        "id, user_id, title, record_type, facility, record_date, "
        "file_name, file_mime, file_path, ocr_status, created_at"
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

    def records_for_admin(self, search="", record_type=""):
        columns = ", ".join(f"r.{column.strip()}" for column in self._RECORD_COLUMNS.split(","))
        query = (
            f"SELECT {columns}, u.name AS owner_name FROM vault_records r "
            "JOIN users u ON u.id = r.user_id WHERE 1 = 1"
        )
        params = []
        if search:
            like = f"%{search}%"
            query += (
                " AND (r.title LIKE %s OR r.facility LIKE %s "
                "OR r.record_type LIKE %s OR u.name LIKE %s)"
            )
            params.extend([like, like, like, like])
        if record_type:
            query += " AND r.record_type = %s"
            params.append(record_type)
        query += " ORDER BY r.record_date DESC, r.id DESC"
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

    def count_all(self):
        db = Database()
        try:
            return db.fetch_one(
                "SELECT COUNT(*) AS total FROM vault_records"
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

    def record_types_all(self):
        db = Database()
        try:
            rows = db.fetch_all(
                "SELECT DISTINCT record_type FROM vault_records "
                "ORDER BY record_type"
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

    def record_by_id(self, record_id):
        db = Database()
        try:
            return db.fetch_one(
                f"SELECT {self._RECORD_COLUMNS} FROM vault_records "
                "WHERE id = %s",
                (record_id,),
            )
        finally:
            db.close()

    def delete_record(self, record_id, user_id):
        db = Database()
        try:
            db.execute(
                "DELETE FROM vault_records WHERE id = %s AND user_id = %s",
                (record_id, user_id),
            )
            return True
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
        ocr_status="stored",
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
                "SELECT p.id, u.id AS user_id, "
                "COALESCE(NULLIF(p.blood_group, ''), 'Not recorded') AS blood_group, "
                "COALESCE(NULLIF(p.allergies, ''), NULLIF(u.allergies, ''), "
                "'None recorded') AS allergies, p.updated_at "
                "FROM users u LEFT JOIN patient_health_profiles p "
                "ON p.user_id = u.id WHERE u.id = %s",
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

    def share_link_by_token(self, token):
        db = Database()
        try:
            return db.fetch_one(
                "SELECT id, user_id, recipient, scope, access_token, "
                "expires_at, is_active, created_at FROM vault_share_links "
                "WHERE access_token = %s AND is_active = 1",
                (token,),
            )
        finally:
            db.close()

    def records_for_share(self, link):
        user_id = link["user_id"]
        scope = str(link.get("scope") or "").strip()
        query = (
            f"SELECT {self._RECORD_COLUMNS} FROM vault_records "
            "WHERE user_id = %s"
        )
        params = [user_id]
        if scope and scope.lower() != "all vault records":
            clauses = ["title LIKE %s", "record_type LIKE %s"]
            like = f"%{scope}%"
            params.extend([like, like])
            if scope.lower().endswith("s") and len(scope) > 1:
                singular_like = f"%{scope[:-1]}%"
                clauses.extend(["title LIKE %s", "record_type LIKE %s"])
                params.extend([singular_like, singular_like])
            query += " AND (" + " OR ".join(clauses) + ")"
        query += " ORDER BY record_date DESC, id DESC"
        db = Database()
        try:
            return db.fetch_all(query, tuple(params))
        finally:
            db.close()

    def log_audit(self, user_id, action, detail, record_count=0):
        db = Database()
        try:
            return db.execute(
                "INSERT INTO vault_audit_logs "
                "(user_id, action, detail, record_count) VALUES (%s, %s, %s, %s)",
                (user_id, action, detail[:500], record_count),
            )
        finally:
            db.close()

    def audit_logs_for_user(self, user_id):
        db = Database()
        try:
            return db.fetch_all(
                "SELECT id, user_id, action, detail, record_count, created_at "
                "FROM vault_audit_logs WHERE user_id = %s "
                "ORDER BY created_at DESC, id DESC",
                (user_id,),
            )
        finally:
            db.close()
