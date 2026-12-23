from app.models.database import Database


class PasswordResetModel:
    """Stores hashed 6-digit codes that let a user reset their password."""

    def issue_code(self, user_id, code_hash, ttl_minutes):
        """Replace any earlier code for this user with a fresh one."""
        db = Database()
        try:
            with db.transaction():
                db.execute(
                    "DELETE FROM password_reset_codes WHERE user_id = %s", (user_id,)
                )
                db.execute(
                    "INSERT INTO password_reset_codes (user_id, code_hash, expires_at) "
                    "VALUES (%s, %s, DATE_ADD(NOW(), INTERVAL %s MINUTE))",
                    (user_id, code_hash, ttl_minutes),
                )
        finally:
            db.close()

    def find_active(self, user_id):
        """Return the latest unused, unexpired code for this user, or None."""
        db = Database()
        try:
            return db.fetch_one(
                "SELECT id, user_id, code_hash, attempts FROM password_reset_codes "
                "WHERE user_id = %s AND used_at IS NULL AND expires_at > NOW() "
                "ORDER BY id DESC LIMIT 1",
                (user_id,),
            )
        finally:
            db.close()

    def increment_attempts(self, reset_id):
        db = Database()
        try:
            db.execute(
                "UPDATE password_reset_codes SET attempts = attempts + 1 WHERE id = %s",
                (reset_id,),
            )
        finally:
            db.close()

    def mark_used(self, reset_id):
        db = Database()
        try:
            db.execute(
                "UPDATE password_reset_codes SET used_at = NOW() WHERE id = %s",
                (reset_id,),
            )
        finally:
            db.close()

    def delete_for_user(self, user_id):
        db = Database()
        try:
            db.execute(
                "DELETE FROM password_reset_codes WHERE user_id = %s", (user_id,)
            )
        finally:
            db.close()
